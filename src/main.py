"""Turn heat-capacity data in an Excel workbook into publication-ready figures.

Each sheet of the workbook is one sample; the sheet name becomes its legend
label. See README.md for the expected columns.
"""

from __future__ import annotations

import argparse
import logging
import re
import sys
import zipfile
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
import matplotlib.transforms as mtransforms
import numpy as np
import pandas as pd
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.mathtext import MathTextParser
from openpyxl.utils.exceptions import InvalidFileException

log = logging.getLogger("figure_generator")

STYLE_PATH = Path(__file__).resolve().parent.parent / "style.mplstyle"

# Per-sample styling. Markers and colours cycle independently, so a sample's
# look depends only on its sheet position and stays the same in every figure.
MARKERS = ("o", "v", "D", "^", "s", "*", "p", "h", "<", ">")
COLORS = (
    "#7F7F7F",
    "#0000FF",
    "#00D100",
    "#CC8800",
    "#FF33CC",
    "#00B3B3",
    "#8000FF",
    "#FF0000",
    "#996633",
)

# Layout
DEFAULT_FIGSIZE = (5.0, 3.5)
INSET_BOUNDS = (0.50, 0.10, 0.40, 0.40)  # x0, y0, width, height (axes fraction)
INSET_MARGIN = 0.10
# Data to the right of the inset's left edge is kept above this axes fraction.
INSET_CLEARANCE = INSET_BOUNDS[1] + INSET_BOUNDS[3] + INSET_MARGIN
MAJOR_TICKS = 7
INSET_X_TICKS = 8
INSET_Y_TICKS = 5
LINE_WIDTH = 0.7
LEGEND_FONTSIZE = 8
INSET_LABEL_SIZE = 8
LEGEND_ANCHORS = {"upper left": (0.05, 0.95), "upper right": (0.95, 0.95)}

# Axis labels (quantity / unit throughout)
CP_UNITS = r"\mathrm{J\cdot K^{-1}\!\!\cdot mol^{-1}}"
T_KELVIN_LABEL = r"$T\,/\,\mathrm{K}$"
HEAT_CAPACITY_LABEL = rf"$C_{{p,\mathrm{{m}}}}\,/\,({CP_UNITS})$"
DEVIATION_LABEL = (
    r"$100\,(C_{p,\mathrm{m}} - C_{p,\mathrm{fit}})\,/\,C_{p,\mathrm{fit}}$"
)
TRANSITION_LABEL = (
    rf"$(C_{{p,\mathrm{{m}}}} - C_{{p,\mathrm{{lattice}}}})\,/\,({CP_UNITS})$"
)
T_CELSIUS_LABEL = r"$T\,/\,^{\circ}\mathrm{C}$"
MASS_PERCENT_LABEL = r"$\mathrm{Mass}\,/\,\%$"

# Workbook columns
MEASURED_T = "Measured Temperature"
MEASURED_CP = "Measured Heat Capacity"
SMOOTHED_T = "Smoothed Temperature"
SMOOTHED_CP = "Smoothed Heat Capacity"
FIT_DEVIATIONS = "Fit Deviations"
TRANSITION_T = "Transition Temperature"
TRANSITION_CP = "Transition Heat Capacity"
SPLINE_T = "Spline Temperature"
SPLINE_CP = "Spline Heat Capacity"
TGA_T = "TGA Temperature"
TGA_MASS = "TGA Mass Loss"

OUTPUT_FORMATS = ("svg", "pdf", "png", "jpg")

_MATHTEXT_ESCAPES = {"$": r"\$", "%": r"\%", "#": r"\#", " ": r"\ "}
_mathtext_parser = MathTextParser("path")


# --------------------------------------------------------------------------
# Labels and names
# --------------------------------------------------------------------------


def mathtext_label(name: str) -> str:
    """Return a legend label for a sheet name.

    `_` and `^` are kept so names like ``Gd_2O_3`` render with subscripts.
    Characters with special meaning in mathtext are escaped. If the result
    still isn't valid mathtext (e.g. a trailing ``_``), the plain name is used.
    """
    body = "".join(_MATHTEXT_ESCAPES.get(ch, ch) for ch in name)
    label = rf"$\mathrm{{{body}}}$"
    try:
        _mathtext_parser.parse(label)
    except ValueError:
        return name.replace("$", r"\$")
    return label


def slugify(name: str) -> str:
    """Turn a sheet name into a safe file-name fragment."""
    slug = re.sub(r"[^A-Za-z0-9._-]+", "_", name).strip("._")
    return slug or "sheet"


# --------------------------------------------------------------------------
# Data
# --------------------------------------------------------------------------


@dataclass(frozen=True, eq=False)
class Sample:
    index: int
    name: str
    slug: str
    data: pd.DataFrame

    @property
    def marker(self) -> str:
        return MARKERS[self.index % len(MARKERS)]

    @property
    def color(self) -> str:
        return COLORS[self.index % len(COLORS)]

    @property
    def label(self) -> str:
        return mathtext_label(self.name)

    def columns(self, *names: str) -> pd.DataFrame | None:
        """Return the named columns as numbers, without incomplete rows.

        Returns None if any column is missing from the sheet. The result may be
        empty if no row has a value in every column.
        """
        if any(n not in self.data.columns for n in names):
            return None
        numeric = self.data[list(names)].apply(pd.to_numeric, errors="coerce")
        return numeric.dropna().reset_index(drop=True)


def make_samples(sheets: dict[str, pd.DataFrame]) -> list[Sample]:
    """Wrap sheets as samples, giving each a unique file-name slug."""
    samples: list[Sample] = []
    used: set[str] = set()
    for index, (name, df) in enumerate(sheets.items()):
        base = slugify(str(name))
        slug, n = base, 2
        while slug.lower() in used:
            slug = f"{base}_{n}"
            n += 1
        used.add(slug.lower())
        samples.append(Sample(index, str(name), slug, df))
    return samples


def load_samples(path: str | Path) -> list[Sample]:
    sheets = pd.read_excel(path, sheet_name=None, engine="openpyxl")
    log.info("Detected sheets: %s", list(sheets))
    return make_samples({str(k): v for k, v in sheets.items()})


def series_with(
    samples: Sequence[Sample], *names: str, figure: str, required: bool = True
) -> list[tuple[Sample, pd.DataFrame]]:
    """Collect samples that have usable data in the named columns.

    Skipped samples are logged as warnings when the figure needs every sheet
    (`required`), or as info when the columns are optional per sheet.
    """
    level = logging.WARNING if required else logging.INFO
    found: list[tuple[Sample, pd.DataFrame]] = []
    for sample in samples:
        df = sample.columns(*names)
        if df is None:
            missing = [n for n in names if n not in sample.data.columns]
            log.log(level, "%s: skipping '%s' (missing %s)", figure, sample.name,
                    ", ".join(missing))
        elif df.empty:
            log.log(level, "%s: skipping '%s' (no complete rows)", figure,
                    sample.name)
        else:
            found.append((sample, df))
    return found


# --------------------------------------------------------------------------
# Limits
# --------------------------------------------------------------------------


def pad_limits(lo: float, hi: float, factor: float) -> tuple[float, float]:
    """Push limits outward by (factor - 1) times their distance from zero.

    A factor of 1 means no padding. Unlike multiplying by the factor, this
    never pulls a limit inward when it is negative (or positive, for `lo`).
    """
    extra = factor - 1.0
    return lo - extra * abs(lo), hi + extra * abs(hi)


def nonsingular(lo: float, hi: float) -> tuple[float, float]:
    """Widen a zero-width range so matplotlib can use it as axis limits."""
    a, b = mtransforms.nonsingular(lo, hi, expander=0.1)
    return float(a), float(b)


def extrema(
    t: pd.Series,
    v: pd.Series,
    *,
    at_most: float | None = None,
    above: float | None = None,
) -> tuple[float, float] | None:
    """Min and max of `v` where `t` is in range; None if no point qualifies.

    Uses a mask rather than positions, so `t` need not be sorted.
    """
    mask = pd.Series(True, index=t.index)
    if at_most is not None:
        mask &= t <= at_most
    if above is not None:
        mask &= t > above
    selected = v[mask]
    if selected.empty:
        return None
    return float(selected.min()), float(selected.max())


def clearance_lower_bound(
    region_min: float, y_max: float, clearance: float = INSET_CLEARANCE
) -> float:
    """Lower y-limit that puts `region_min` at the `clearance` axes fraction."""
    return (region_min - clearance * y_max) / (1.0 - clearance)


# --------------------------------------------------------------------------
# Axes helpers
# --------------------------------------------------------------------------


@dataclass
class PlotOptions:
    x_pad: float = 1.05
    y_pad: float = 1.1
    inset_temp: float = 14.8
    make_inset: bool = True
    figsize: tuple[float, float] = DEFAULT_FIGSIZE


def new_figure(opts: PlotOptions) -> tuple[Figure, Axes]:
    fig, ax = plt.subplots(figsize=opts.figsize, layout="constrained")
    return fig, ax


def plot_points(ax: Axes, t: pd.Series, v: pd.Series, sample: Sample,
                *, legend: bool = True, clip: bool = False) -> None:
    ax.plot(
        t,
        v,
        linestyle="none",
        marker=sample.marker,
        color=sample.color,
        zorder=5,
        clip_on=clip,
        label=sample.label if legend else None,
    )


def plot_curve(ax: Axes, t: pd.Series, v: pd.Series, *, color: str = "black",
               label: str | None = None) -> None:
    ax.plot(t, v, linestyle="-", linewidth=LINE_WIDTH, color=color,
            marker="None", zorder=2, label=label)


def snap_to_ticks(ax: Axes, *, x: bool, y: bool, x_ticks: int = MAJOR_TICKS,
                  y_ticks: int = MAJOR_TICKS) -> None:
    """Set the tick count, then optionally widen limits to the outer ticks."""
    ax.xaxis.set_major_locator(ticker.MaxNLocator(x_ticks))
    ax.yaxis.set_major_locator(ticker.MaxNLocator(y_ticks))
    if x:
        locs = ax.get_xticks()
        ax.set_xlim(locs[0], locs[-1])
    if y:
        locs = ax.get_yticks()
        ax.set_ylim(locs[0], locs[-1])


def remove_overlapping_ticks(ax: Axes, *, keep_x_min: bool = False,
                             keep_y_max: bool = False) -> None:
    """Hide major tick marks that sit on the axes edges."""

    def hide(locs: np.ndarray, ticks: list, lo: float, hi: float,
             keep: Callable[[bool], bool]) -> None:
        if len(locs) != len(ticks):
            return
        for loc, tick in zip(locs, ticks):
            at_lo, at_hi = np.isclose(loc, lo), np.isclose(loc, hi)
            if (at_lo or at_hi) and not keep(bool(at_lo)):
                tick.tick1line.set_visible(False)
                tick.tick2line.set_visible(False)

    x_lo, x_hi = ax.get_xlim()
    y_lo, y_hi = ax.get_ylim()
    hide(ax.get_xticks(), ax.xaxis.get_major_ticks(), x_lo, x_hi,
         lambda at_lo: keep_x_min and at_lo)
    hide(ax.get_yticks(), ax.yaxis.get_major_ticks(), y_lo, y_hi,
         lambda at_lo: keep_y_max and not at_lo)


def add_legend(ax: Axes, loc: str) -> None:
    ax.legend(loc=loc, bbox_to_anchor=LEGEND_ANCHORS[loc], frameon=False,
              fontsize=LEGEND_FONTSIZE)


def format_main_axes(
    ax: Axes,
    xlim: tuple[float, float],
    ylim: tuple[float, float],
    x_label: str,
    y_label: str,
    *,
    legend_loc: str,
    snap_x: bool,
) -> None:
    """Apply limits, ticks, labels and legend to a figure's main axes.

    Heat-capacity and deviation figures don't snap x, because their x-limit
    comes from the user's --x-padding; transition and TGA figures snap both.
    """
    ax.set_xlim(*nonsingular(*xlim))
    ax.set_ylim(*nonsingular(*ylim))
    snap_to_ticks(ax, x=snap_x, y=True)
    remove_overlapping_ticks(ax)
    ax.set_xlabel(x_label)
    ax.set_ylabel(y_label)
    add_legend(ax, legend_loc)


def format_inset(inset: Axes, xlim: tuple[float, float],
                 ylim: tuple[float, float]) -> None:
    inset.set_xlim(*nonsingular(*xlim))
    inset.set_ylim(*nonsingular(*ylim))

    inset.yaxis.tick_right()
    inset.yaxis.set_label_position("right")
    inset.spines["top"].set_visible(False)
    inset.spines["left"].set_visible(False)
    inset.tick_params(axis="both", which="both", direction="in", top=False,
                      left=False, right=True, bottom=True,
                      labelsize=INSET_LABEL_SIZE)

    snap_to_ticks(inset, x=True, y=True, x_ticks=INSET_X_TICKS,
                  y_ticks=INSET_Y_TICKS)
    remove_overlapping_ticks(inset, keep_x_min=True, keep_y_max=True)


def add_zero_line(*axes: Axes | None) -> None:
    for ax in axes:
        if ax is not None:
            ax.axhline(0, linestyle="-", linewidth=LINE_WIDTH, color="black",
                       zorder=2)


# --------------------------------------------------------------------------
# Figures
# --------------------------------------------------------------------------


def heat_capacity_figure(samples: Sequence[Sample],
                         opts: PlotOptions) -> Figure | None:
    """All samples' heat capacity on one plot, with a low-temperature inset.

    The inset is drawn when any sample has data at or below `inset_temp`.
    """
    series = series_with(samples, MEASURED_T, MEASURED_CP,
                         figure="Heat capacity")
    if not series:
        return None

    fig, ax = new_figure(opts)
    low = [extrema(df[MEASURED_T], df[MEASURED_CP], at_most=opts.inset_temp)
           for _, df in series]
    low_ext = [e for e in low if e is not None]
    inset = ax.inset_axes(INSET_BOUNDS) if low_ext else None

    for sample, df in series:
        smoothed = sample.columns(SMOOTHED_T, SMOOTHED_CP)
        for target in (ax, inset):
            if target is None:
                continue
            plot_points(target, df[MEASURED_T], df[MEASURED_CP], sample,
                        legend=target is ax, clip=target is not ax)
            if smoothed is not None and not smoothed.empty:
                plot_curve(target, smoothed[SMOOTHED_T], smoothed[SMOOTHED_CP])

    t_max = max(float(df[MEASURED_T].max()) for _, df in series)
    cp_max = max(float(df[MEASURED_CP].max()) for _, df in series)
    format_main_axes(
        ax,
        (0.0, pad_limits(0.0, t_max, opts.x_pad)[1]),
        (0.0, pad_limits(0.0, cp_max, opts.y_pad)[1]),
        T_KELVIN_LABEL,
        HEAT_CAPACITY_LABEL,
        legend_loc="upper left",
        snap_x=False,
    )
    if inset is not None:
        inset_hi = max(e[1] for e in low_ext)
        format_inset(inset, (0.0, opts.inset_temp),
                     (0.0, pad_limits(0.0, inset_hi, opts.y_pad)[1]))
    return fig


def deviations_figure(series: Sequence[tuple[Sample, pd.DataFrame]],
                      opts: PlotOptions) -> Figure:
    """Fit deviations for one or more samples on one plot.

    With an inset, the lower y-limit is lowered so data to the right of the
    inset's left edge stays above it. Both y-ranges always include zero.
    """
    fig, ax = new_figure(opts)

    t_max = max(float(df[MEASURED_T].max()) for _, df in series)
    d_min = min(0.0, min(float(df[FIT_DEVIATIONS].min()) for _, df in series))
    d_max = max(0.0, max(float(df[FIT_DEVIATIONS].max()) for _, df in series))
    x_hi = pad_limits(0.0, t_max, opts.x_pad)[1]
    y_lo, y_hi = pad_limits(d_min, d_max, opts.y_pad)

    low = [extrema(df[MEASURED_T], df[FIT_DEVIATIONS], at_most=opts.inset_temp)
           for _, df in series]
    low_ext = [e for e in low if e is not None]
    inset = (ax.inset_axes(INSET_BOUNDS)
             if opts.make_inset and low_ext else None)

    for sample, df in series:
        plot_points(ax, df[MEASURED_T], df[FIT_DEVIATIONS], sample)
        if inset is not None:
            plot_points(inset, df[MEASURED_T], df[FIT_DEVIATIONS], sample,
                        legend=False, clip=True)

    if inset is not None:
        inset_left = INSET_BOUNDS[0] * x_hi
        right = [extrema(df[MEASURED_T], df[FIT_DEVIATIONS], above=inset_left)
                 for _, df in series]
        right_mins = [e[0] for e in right if e is not None]
        if right_mins:
            y_lo = min(y_lo, clearance_lower_bound(min(right_mins), y_hi))

    format_main_axes(ax, (0.0, x_hi), (y_lo, y_hi), T_KELVIN_LABEL,
                     DEVIATION_LABEL, legend_loc="upper right", snap_x=False)
    if inset is not None:
        i_lo = min(0.0, min(e[0] for e in low_ext))
        i_hi = max(0.0, max(e[1] for e in low_ext))
        format_inset(inset, (0.0, opts.inset_temp),
                     pad_limits(i_lo, i_hi, opts.y_pad))
    add_zero_line(ax, inset)
    return fig


def transition_figure(sample: Sample, points: pd.DataFrame,
                      spline: pd.DataFrame, opts: PlotOptions) -> Figure:
    """Transition heat capacity with its spline fit, for one sample."""
    fig, ax = new_figure(opts)
    plot_points(ax, points[TRANSITION_T], points[TRANSITION_CP], sample)
    plot_curve(ax, spline[SPLINE_T], spline[SPLINE_CP])

    t = pd.concat([points[TRANSITION_T], spline[SPLINE_T]])
    cp = pd.concat([points[TRANSITION_CP], spline[SPLINE_CP]])
    cp_lo, cp_hi = float(cp.min()), float(cp.max())
    format_main_axes(
        ax,
        (float(t.min()), float(t.max())),
        (cp_lo, pad_limits(cp_lo, cp_hi, opts.y_pad)[1]),
        T_KELVIN_LABEL,
        TRANSITION_LABEL,
        legend_loc="upper right",
        snap_x=True,
    )
    return fig


def tga_figure(sample: Sample, df: pd.DataFrame, opts: PlotOptions) -> Figure:
    """TGA mass against temperature, for one sample."""
    fig, ax = new_figure(opts)
    plot_curve(ax, df[TGA_T], df[TGA_MASS], color=sample.color,
               label=sample.label)

    m_lo, m_hi = float(df[TGA_MASS].min()), float(df[TGA_MASS].max())
    format_main_axes(
        ax,
        (float(df[TGA_T].min()), float(df[TGA_T].max())),
        (pad_limits(m_lo, m_hi, opts.y_pad)[0], m_hi),
        T_CELSIUS_LABEL,
        MASS_PERCENT_LABEL,
        legend_loc="upper right",
        snap_x=True,
    )
    return fig


def save_figure(fig: Figure, out_dir: Path, stem: str, fmt: str) -> Path:
    path = out_dir / f"{stem}.{fmt}"
    fig.savefig(path, format=fmt)
    plt.close(fig)
    log.info("Figure saved to: %s", path)
    return path


# --------------------------------------------------------------------------
# Pipeline
# --------------------------------------------------------------------------


def generate_figures(samples: Sequence[Sample], args: argparse.Namespace,
                     out_dir: Path) -> list[Path]:
    opts = PlotOptions(
        x_pad=args.x_padding,
        y_pad=args.y_padding,
        inset_temp=args.inset_temp,
        make_inset=args.make_inset,
        figsize=(args.fig_width, args.fig_height),
    )
    fmt: str = args.format
    saved: list[Path] = []

    with plt.style.context(STYLE_PATH):
        if args.heat_capacity:
            fig = heat_capacity_figure(samples, opts)
            if fig is not None:
                saved.append(save_figure(fig, out_dir, "heat_capacity", fmt))

        if args.deviations:
            series = series_with(samples, MEASURED_T, FIT_DEVIATIONS,
                                 figure="Deviations")
            if series and args.dev_split:
                for sample, df in series:
                    fig = deviations_figure([(sample, df)], opts)
                    saved.append(save_figure(fig, out_dir,
                                             f"deviations_{sample.slug}", fmt))
            elif series:
                fig = deviations_figure(series, opts)
                saved.append(save_figure(fig, out_dir, "deviations", fmt))

        if args.transition:
            # Points and spline columns can differ in length, so read them
            # separately rather than dropping rows across all four.
            for sample in samples:
                points = sample.columns(TRANSITION_T, TRANSITION_CP)
                spline = sample.columns(SPLINE_T, SPLINE_CP)
                if (points is None or spline is None or points.empty
                        or spline.empty):
                    log.info("Transition: skipping '%s' (no transition and "
                             "spline data)", sample.name)
                    continue
                fig = transition_figure(sample, points, spline, opts)
                saved.append(save_figure(fig, out_dir,
                                         f"transition_{sample.slug}", fmt))

        if args.tga:
            for sample, df in series_with(samples, TGA_T, TGA_MASS,
                                          figure="TGA", required=False):
                fig = tga_figure(sample, df, opts)
                saved.append(save_figure(fig, out_dir, f"tga_{sample.slug}",
                                         fmt))

    if not saved:
        log.warning("No figures were produced.")
    return saved


# --------------------------------------------------------------------------
# Command line
# --------------------------------------------------------------------------


def str_to_bool(value: str) -> bool:
    lowered = value.strip().lower()
    if lowered in {"true", "1", "t", "y", "yes"}:
        return True
    if lowered in {"false", "0", "f", "n", "no"}:
        return False
    raise argparse.ArgumentTypeError(f"expected true or false, got '{value}'")


def add_bool_flag(parser: argparse.ArgumentParser, short: str | None,
                  long: str, default: bool, help: str) -> None:
    """Add --name/--no-name, plus a short form that takes an optional value.

    The short form keeps older invocations like `-d false` working; `-d` on
    its own means true.
    """
    dest = long.lstrip("-").replace("-", "_")
    parser.add_argument(long, dest=dest, action=argparse.BooleanOptionalAction,
                        default=default, help=help)
    if short:
        parser.add_argument(short, dest=dest, type=str_to_bool, nargs="?",
                            const=True, default=argparse.SUPPRESS,
                            metavar="BOOL", help=f"Same as {long}/--no-"
                            f"{long.lstrip('-')}.")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Automated pipeline to process Excel data into "
        "publication-ready figures."
    )
    parser.add_argument("-i", "--input", required=True,
                        help="Path to input Excel file.")
    parser.add_argument("-o", "--output-dir", default="./figures",
                        help="Path to output directory.")
    parser.add_argument("-f", "--format", choices=OUTPUT_FORMATS,
                        default="svg", help="Output file format.")
    parser.add_argument("-x", "--x-padding", type=float, default=1.05,
                        help="Padding for x-axes. 1 means no padding.")
    parser.add_argument("-y", "--y-padding", type=float, default=1.1,
                        help="Padding for y-axes. 1 means no padding.")
    parser.add_argument("-t", "--inset-temp", type=float, default=14.8,
                        help="Maximum temperature of the inset.")
    parser.add_argument("--fig-width", type=float, default=DEFAULT_FIGSIZE[0],
                        help="Figure width in inches.")
    parser.add_argument("--fig-height", type=float,
                        default=DEFAULT_FIGSIZE[1],
                        help="Figure height in inches.")
    add_bool_flag(parser, None, "--heat-capacity", True,
                  "Generate the heat-capacity figure.")
    add_bool_flag(parser, None, "--deviations", True,
                  "Generate deviation figures.")
    add_bool_flag(parser, "-d", "--dev-split", True,
                  "One deviation figure per sample instead of a combined one.")
    add_bool_flag(parser, "-m", "--make-inset", True,
                  "Add a low-temperature inset to deviation figures.")
    add_bool_flag(parser, "-g", "--tga", False, "Generate TGA figures.")
    add_bool_flag(parser, "-k", "--transition", False,
                  "Generate transition figures.")
    return parser


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.x_padding < 1 or args.y_padding < 1:
        parser.error("padding must be at least 1 (1 means no padding)")
    if args.inset_temp <= 0:
        parser.error("--inset-temp must be positive")
    if args.fig_width <= 0 or args.fig_height <= 0:
        parser.error("figure dimensions must be positive")
    return args


def main(argv: Sequence[str] | None = None) -> int:
    # Sheet names often contain characters (e.g. "⋅") that a Windows console
    # can't encode; replace them rather than crash.
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(errors="backslashreplace")

    args = parse_args(argv)
    # Configure only this script's logger, so matplotlib's own INFO messages
    # (font substitutions and the like) stay hidden.
    if not log.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(message)s"))
        log.addHandler(handler)
    log.setLevel(logging.INFO)

    out_dir = Path(args.output_dir)
    log.info("Loading data from: %s", args.input)
    log.info("Output directory: %s", out_dir)

    try:
        samples = load_samples(args.input)
    except (OSError, ValueError, InvalidFileException,
            zipfile.BadZipFile) as e:
        log.error("Could not read %s: %s", args.input, e)
        return 1

    out_dir.mkdir(parents=True, exist_ok=True)
    generate_figures(samples, args, out_dir)
    return 0


if __name__ == "__main__":
    sys.exit(main())
