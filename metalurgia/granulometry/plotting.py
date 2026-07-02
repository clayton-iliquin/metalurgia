"""Plotting class for granulometric curves (matplotlib only)."""

from __future__ import annotations

from typing import Optional

from metalurgia.granulometry.curve import GranulometricCurve
from metalurgia.granulometry.models import fit_gaudin_schumann, fit_rosin_rammler

# Default color cycle for experimental curves
_COLORS = ["red", "blue", "green", "orange", "purple", "brown", "pink", "gray"]
_MARKERS = ["o", "s", "D", "^", "v", "<", ">", "p"]


class GranulometryPlot:
    """Builder for log-log particle size distribution plots.

    Supports multiple curves on the same plot, with optional
    Rosin-Rammler and Gaudin-Schumann model overlays.

    Example::

        plot = GranulometryPlot(title="PSD Comparison")
        plot.add_curve(curve1, label="Feed", rr=True, ggs=True)
        plot.add_curve(curve2, label="Product")
        plot.add_hline(80.0)
        plot.add_vline(150.0)
        fig = plot.figure()
        fig.savefig("psd.png")
    """

    def __init__(
        self,
        title: str = "Particle Size Distribution",
        figsize: tuple[float, float] = (10, 7),
    ) -> None:
        self._title = title
        self._figsize = figsize
        self._curves: list[dict] = []
        self._hlines: list[dict] = []
        self._vlines: list[dict] = []

    def add_curve(
        self,
        curve: GranulometricCurve,
        label: str = "Exp",
        rr: bool = False,
        ggs: bool = False,
        color: Optional[str] = None,
        marker: Optional[str] = None,
    ) -> None:
        """Add a granulometric curve to the plot.

        Args:
            curve: A GranulometricCurve instance.
            label: Legend label for the experimental data.
            rr: If True, fit and overlay a Rosin-Rammler model.
            ggs: If True, fit and overlay a Gaudin-Schumann model.
            color: Override color for the experimental line.
            marker: Override marker for the experimental line.
        """
        idx = len(self._curves)
        resolved_color = color or _COLORS[idx % len(_COLORS)]
        resolved_marker = marker or _MARKERS[idx % len(_MARKERS)]

        entry: dict = {
            "curve": curve,
            "label": label,
            "color": resolved_color,
            "marker": resolved_marker,
            "rr": rr,
            "ggs": ggs,
        }
        self._curves.append(entry)

    def add_hline(
        self,
        y: float,
        color: str = "blue",
        linestyle: str = "-",
        alpha: float = 0.7,
    ) -> None:
        """Add a horizontal reference line.

        Args:
            y: Y-axis value (% passing).
            color: Line color.
            linestyle: Line style.
            alpha: Line transparency.
        """
        self._hlines.append({"y": y, "color": color, "linestyle": linestyle, "alpha": alpha})

    def add_vline(
        self,
        x: float,
        color: str = "blue",
        linestyle: str = "-",
        alpha: float = 0.7,
    ) -> None:
        """Add a vertical reference line.

        Args:
            x: X-axis value (particle size in microns).
            color: Line color.
            linestyle: Line style.
            alpha: Line transparency.
        """
        self._vlines.append({"x": x, "color": color, "linestyle": linestyle, "alpha": alpha})

    def figure(self):
        """Build and return the matplotlib Figure.

        Returns:
            matplotlib.figure.Figure with the configured plot.

        Raises:
            ImportError: If matplotlib is not installed (it is an optional
                dependency; install it with ``pip install "metalurgia[plot]"``).
        """
        try:
            import matplotlib.pyplot as plt
        except ImportError as exc:
            raise ImportError(
                "matplotlib is required for plotting but is not installed. "
                'Install it with: pip install "metalurgia[plot]"'
            ) from exc

        fig, ax = plt.subplots(figsize=self._figsize)

        for entry in self._curves:
            curve = entry["curve"]
            color = entry["color"]
            marker = entry["marker"]
            label = entry["label"]

            # Experimental data
            ax.plot(
                curve.sizes,
                curve.cum_passing,
                color=color,
                marker=marker,
                linestyle="-",
                markersize=6,
                label=label,
            )

            # GGS overlay
            if entry["ggs"]:
                ggs_result = fit_gaudin_schumann(curve)
                ax.plot(
                    ggs_result.sizes,
                    ggs_result.fitted_values,
                    color="mediumorchid",
                    marker="x",
                    linestyle="--",
                    markersize=6,
                    label=f"GGS ({label})" if len(self._curves) > 1 else "GGS",
                )

            # RR overlay
            if entry["rr"]:
                rr_result = fit_rosin_rammler(curve)
                ax.plot(
                    rr_result.sizes,
                    rr_result.fitted_values,
                    color="cyan",
                    marker="*",
                    linestyle="--",
                    markersize=8,
                    label=f"RR ({label})" if len(self._curves) > 1 else "RR",
                )

        # Reference lines
        for h in self._hlines:
            ax.axhline(y=h["y"], color=h["color"], linestyle=h["linestyle"], alpha=h["alpha"])
        for v in self._vlines:
            ax.axvline(x=v["x"], color=v["color"], linestyle=v["linestyle"], alpha=v["alpha"])

        # Axes configuration
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_xlim(10, 100_000)
        ax.set_ylim(1, 100)
        ax.set_xlabel("Particle Size, microns")
        ax.set_ylabel("% Passing indicated Size")
        ax.set_title(self._title)
        ax.grid(True, which="both", linestyle="-", alpha=0.3)
        ax.legend()

        fig.tight_layout()
        return fig
