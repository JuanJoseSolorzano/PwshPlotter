# plot

A small command line tool that plots numeric data with [Plotly](https://plotly.com/python/).
It accepts ranges, number lists, JSON files, or data piped from PowerShell, and opens
an interactive chart in your browser.

## Requirements

- Python >= 3.8
- [`plotly`](https://pypi.org/project/plotly/) (installed automatically)

## Installation

From the project root:

```powershell
python -m build
python -m pip install .
```

This installs a global `plot` command (`plot.exe` on Windows). Check it with:

```powershell
plot -h
```

## Usage

```
plot [data ...]
```

`data` can be any mix of the inputs below. With no arguments, `plot` reads data from a pipe.

### Ranges — `[start...end]`

Expands into a list of numbers (inclusive on both ends).

```powershell
plot [0...100]        # 0, 1, 2, ..., 100
plot [10...0]         # counts down: 10, 9, ..., 0
plot [0.0...5]        # floats: 0.0, 1.0, ..., 5.0
```

### Number lists

Comma or space separated numbers become a single trace. Scientific notation is supported.

```powershell
plot 1,2,3,4,5
plot "1 2 3 4 5"
plot 1e-3,2e-3,3e-3
```

### Named traces — `name:...`

Prefix any range or list with `name:` to label the trace. A trace named `time`
(or `x`) becomes the shared **x-axis** for every other trace, giving you *data vs time*.

```powershell
plot 'data':[0...100] 'time':[0...100]
plot 'speed':1,2,3 'accel':4,5,6
```

### Multiple traces

Pass several tokens to draw several traces on the same chart.

```powershell
plot [0...50] [0...100] [0...25]
```

### JSON files

Pass a path ending in `.json`. Two shapes are recognized:

- **Nested** — one trace per group, each drawn against its own time axis:

  ```json
  {
    "FUELP":  { "time": [0.0, 0.1, 0.2], "data": [3.2, 3.4, 3.1] },
    "MARKER": { "time": [0.0, 0.1, 0.2], "data": [0, 0, 1] }
  }
  ```

- **Flat** — one trace per signal name:

  ```json
  { "signal_a": [1, 2, 3], "signal_b": [4, 5, 6] }
  ```

```powershell
plot recording.mat.json
```

## PowerShell integration

`plot` reads piped data, which avoids Windows' command line length limit for large arrays.
Parse your data into an object, then pipe the arrays in.

```powershell
$info = Get-Content .\recording.mat.json -Raw | ConvertFrom-Json
```

### Plot a single data array

```powershell
$info.FUELP.data | plot
```

The values are drawn as one trace against their index.

### Plot data vs time

```powershell
$info.FUELP.time, $info.FUELP.data | plot
```

PowerShell sends the time values first, then the data values. `plot` recognizes the
leading **time axis** because it is strictly increasing, splits the stream in half, and
plots data vs time.

### Columnar input

You can also pipe rows of `time,data` (an optional first line names the columns). The
first column is always the x-axis; extra columns become additional traces.

```powershell
"time,data`n0,0`n1,2`n2,4" | plot
"time,speed,accel`n0,0,1`n1,5,1`n2,20,3" | plot
```

## Notes

- **Time detection.** For a flat piped stream of numbers, `plot` treats it as *time + data*
  only when the length is even **and** the first half is strictly increasing (a real time
  axis). Otherwise it is a single data series. If you pipe a single array that happens to be
  a strictly increasing ramp of even length, use the columnar `time,data` form or a JSON
  file to remove the ambiguity.
- **Equal lengths.** When plotting data vs time, the `time` and `data` arrays should have the
  same length; Plotly pairs them up to the shorter one.
- **Quoting on Windows.** If PowerShell objects to the brackets in `[0...100]`, wrap the token
  in quotes: `plot "[0...100]"`.
