"""Plot numeric data with Plotly from the command line or from a pipe.

Run `plot -h` for the summary of accepted inputs. In short you can pass ranges
like [0...100], number lists like 1,2,3, a .json file, or pipe data from
PowerShell with `$obj.data | plot` or `$obj.time, $obj.data | plot`.
"""

import re
import os
import sys
import json
from argparse import ArgumentParser, Namespace

from PwshPlotterLib.plotter import Plotter

# A signed integer or decimal, optionally in scientific notation (e.g. -3, 2.5, 1e-9).
_NUMBER = r"-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?"

# A single bare number, e.g. one element of a PowerShell array.
NUMBER = re.compile(rf"^{_NUMBER}$")

# A range like [start...end], optionally prefixed with a "name:".
RANGE_TOKEN = re.compile(
    rf"^\s*(?:['\"]?(?P<name>[^'\":\[\]]+)['\"]?\s*:\s*)?"
    rf"\[\s*(?P<start>{_NUMBER})\s*\.\.\.\s*(?P<end>{_NUMBER})\s*\]\s*$"
)

# A comma/space separated list of numbers, optionally prefixed with a "name:".
LIST_TOKEN = re.compile(
    rf"^\s*(?:['\"]?(?P<name>[^'\":\[\]]+)['\"]?\s*:\s*)?"
    rf"(?P<values>{_NUMBER}(?:[\s,]+{_NUMBER})*)\s*$"
)

def arg_parser() -> Namespace:
    """Describe the command line interface and return the parsed arguments."""
    parser = ArgumentParser(description="Plot ranges [start...end], number lists, JSON files, or piped data.")
    parser.add_argument(
        "data",
        nargs="*",
        type=str,
        help="e.g. [0...100]  'time':[0...100]  1,2,3  a .json file, or pipe '$obj.data' / '$obj.time,$obj.data'",
    )
    return parser.parse_args()

def to_number(text: str):
    """Return text as an int when possible, otherwise as a float."""
    try:
        return int(text)
    except ValueError:
        return float(text)

def parse_token(token: str):
    """Turn one CLI token into a (name, values) pair.

    Handles "[start...end]" ranges and comma/space number lists, each with an
    optional "name:" prefix. `name` is None when no prefix is present.
    """
    match = RANGE_TOKEN.match(token)
    if match:
        start = to_number(match.group("start"))
        end = to_number(match.group("end"))
        if isinstance(start, int) and isinstance(end, int):
            step = 1 if end >= start else -1
            values = list(range(start, end + step, step))
        else:
            start, end = float(start), float(end)
            step = 1.0 if end >= start else -1.0
            values = [start + step * i for i in range(int(abs(end - start)) + 1)]
        return match.group("name"), values

    match = LIST_TOKEN.match(token)
    if match:
        values = [to_number(part) for part in re.split(r"[\s,]+", match.group("values").strip())]
        return match.group("name"), values

    raise ValueError(f"Invalid token {token!r}; expected [start...end], a number list, or name:...")

def parse_tokens(tokens):
    """Convert CLI tokens into (series, named).

    `series` is a list of y-value lists (unnamed traces) and `named` maps a name
    to its values. Consecutive bare numbers are grouped into a single series.
    """
    series = []
    named = {}
    loose = []  # bare numbers (e.g. a splatted PowerShell array) grouped into one series
    for token in tokens:
        if token.lower().endswith(".json") and os.path.isfile(token):
            if loose:
                series.append(loose)
                loose = []
            json_series, json_named = parse_json_file(token)
            series.extend(json_series)
            named.update(json_named)
        elif NUMBER.match(token):
            loose.append(to_number(token))
        else:
            if loose:
                series.append(loose)
                loose = []
            name, values = parse_token(token)
            if name:
                named[name] = values
            else:
                series.append(values)
    if loose:
        series.append(loose)
    return series, named

def parse_json_file(path: str):
    """Load a JSON file and convert its contents with parse_json_data."""
    with open(path, "r", encoding="utf-8") as handle:
        return parse_json_data(json.load(handle))

def parse_json_data(data):
    """Convert parsed JSON into (series, named).

    Two shapes are recognised:
      - Nested: {"GROUP": {"time": [...], "data": [...]}} -> one trace per group,
        each drawn against its own time axis.
      - Flat:   {"name": [values], ...}                   -> one trace per name.
    """
    series = []
    named = {}
    if isinstance(data, dict) and data and all(isinstance(value, dict) for value in data.values()):
        for group, sub in data.items():
            y_values = sub.get("data", sub.get("y"))
            if y_values is None:
                continue
            x_values = sub.get("time", sub.get("x"))
            named[group] = {"time": x_values, "data": y_values} if x_values is not None else y_values
    elif isinstance(data, dict):
        for name, values in data.items():
            if isinstance(values, list):
                named[name] = values
    elif isinstance(data, list):
        series.append(data)
    return series, named

def split_numbers(line: str):
    """Return the numbers found in one line, or None if it is not all numbers."""
    parts = [part for part in re.split(r"[\s,]+", line.strip()) if part]
    if parts and all(NUMBER.match(part) for part in parts):
        return [to_number(part) for part in parts]
    return None

def _looks_like_time(values):
    """True when values are strictly increasing, i.e. a plausible time axis."""
    return len(values) >= 2 and all(earlier < later for earlier, later in zip(values, values[1:]))

def parse_stream(text: str):
    """Convert piped text into (series, named).

    - Rows of 2+ numbers are read as columns: the first column is the x-axis
      ("time") and the rest are data traces. An optional first line names them.
    - A flat list of one number per line becomes a single data series
      (`$obj.data | plot`). If the length is even and the first half is strictly
      increasing, it is read as a time axis followed by equal-length data
      (`$obj.time, $obj.data | plot`).
    - Anything else is handled like command line tokens.
    """
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if not lines:
        return [], {}

    # A non-numeric first line is treated as column names.
    header = None
    if split_numbers(lines[0]) is None:
        header = [part for part in re.split(r"[\s,]+", lines[0]) if part]
        lines = lines[1:]

    rows = [split_numbers(line) for line in lines]
    all_numeric = bool(rows) and all(row is not None for row in rows)

    # Columns: first column is the x-axis, the remaining columns are data traces.
    if all_numeric and len({len(row) for row in rows}) == 1 and len(rows[0]) >= 2:
        columns = [list(column) for column in zip(*rows)]
        x_name = header[0].lower() if header and header[0].lower() in Plotter.X_KEYS else "time"
        named = {x_name: columns[0]}
        for index, column in enumerate(columns[1:], start=1):
            named[header[index] if header and index < len(header) else f"data{index}"] = column
        return [], named

    # Flat numeric stream. `$obj.time, $obj.data | plot` sends a strictly increasing
    # time axis then data of equal length; `$obj.data | plot` sends a single array.
    if all_numeric and all(len(row) == 1 for row in rows):
        values = [row[0] for row in rows]
        half = len(values) // 2
        if len(values) % 2 == 0 and _looks_like_time(values[:half]):
            return [], {"time": values[:half], "data": values[half:]}
        return [values], {}

    return parse_tokens(lines)

def run():
    """Read data from the command line or a pipe, then plot it."""
    namespace = arg_parser()
    tokens = list(namespace.data)
    # With no arguments, read piped data (also avoids Windows' command line length limit).
    if not tokens and not sys.stdin.isatty():
        series, named = parse_stream(sys.stdin.read())
    else:
        series, named = parse_tokens(tokens)
    Plotter(*series, **named)

if __name__ == "__main__":
    run()