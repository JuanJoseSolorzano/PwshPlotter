import plotly.graph_objects as plotty

class Plotter:
    """Draw one or more line traces with Plotly and open them in the browser.

    Positional arguments are y-value lists (shown as "Trace 1", "Trace 2", ...).
    Keyword arguments are named traces. A keyword named "time" or "x" is used as
    the shared x-axis for every trace. A keyword whose value is a dict with
    "time"/"x" and "data"/"y" keys becomes a trace with its own x-axis.
    """

    X_KEYS = ('time', 'x')  # keyword names that become the shared x-axis

    def __init__(self, *args, **kwargs):
        self.figure = plotty.Figure()

        shared_x, x_title = self._extract_shared_x(kwargs)

        for index, y_values in enumerate(args, start=1):
            self._add_trace(f'Trace {index}', shared_x, y_values)

        for name, value in kwargs.items():
            if isinstance(value, dict):
                trace_x = value.get('time', value.get('x', shared_x))
                trace_y = value.get('data', value.get('y'))
            else:
                trace_x, trace_y = shared_x, value
            self._add_trace(name, trace_x, trace_y)

        if not args and not kwargs:
            print("No data to plot.")
            return

        self.figure.update_layout(title='Plot', xaxis_title=x_title, yaxis_title='Y Axis')
        self.figure.show()

    def _extract_shared_x(self, kwargs):
        """Remove and return a "time"/"x" series (and its axis title) from kwargs."""
        for key in self.X_KEYS:
            if key in kwargs:
                return kwargs.pop(key), key.capitalize()
        return None, 'X Axis'

    def _add_trace(self, name, x_values, y_values):
        """Add one line+marker trace to the figure."""
        self.figure.add_trace(plotty.Scatter(
            x=x_values,
            y=y_values,
            name=name,
            mode='lines+markers',
        ))
