"""The four figure types. Each returns a matplotlib Figure without saving it."""

from __future__ import annotations

from collections.abc import Sequence

import pandas as pd
from matplotlib.figure import Figure

from figure_generator.axes import (
    add_inset,
    add_zero_line,
    format_inset,
    format_main_axes,
    new_figure,
    plot_curve,
    plot_points,
)
from figure_generator.config import Config
from figure_generator.data import Sample, series_with
from figure_generator.limits import clearance_lower_bound, extrema, pad_limits

Series = Sequence[tuple[Sample, pd.DataFrame]]


def heat_capacity_series(samples: Sequence[Sample], cfg: Config) -> Series:
    """Samples with measured heat capacity, as frames with `t` and `cp`."""
    cols = cfg.columns
    return series_with(samples, "Heat capacity", t=cols.measured_temperature,
                       cp=cols.measured_heat_capacity)


def deviation_series(samples: Sequence[Sample], cfg: Config) -> Series:
    """Samples with fit deviations, as frames with `t` and `dev`."""
    cols = cfg.columns
    return series_with(samples, "Deviations", t=cols.measured_temperature,
                       dev=cols.fit_deviations)


def heat_capacity_figure(samples: Sequence[Sample],
                         cfg: Config) -> Figure | None:
    """All samples' heat capacity on one plot, with a low-temperature inset.

    The inset is drawn when enabled and any sample has data at or below
    `inset.max_temperature`. Returns None if no sample has the columns.
    """
    series = heat_capacity_series(samples, cfg)
    if not series:
        return None
    ins, pad = cfg.inset, cfg.layout

    fig, ax = new_figure(cfg)
    low = [extrema(df["t"], df["cp"], at_most=ins.max_temperature)
           for _, df in series]
    low_ext = [e for e in low if e is not None]
    inset = add_inset(ax, cfg) if ins.heat_capacity and low_ext else None

    for sample, df in series:
        smoothed = sample.columns(t=cfg.columns.smoothed_temperature,
                                  cp=cfg.columns.smoothed_heat_capacity)
        for target in (ax, inset):
            if target is None:
                continue
            plot_points(target, df["t"], df["cp"], sample, cfg,
                        legend=target is ax, clip=target is not ax)
            if smoothed is not None and not smoothed.empty:
                plot_curve(target, smoothed["t"], smoothed["cp"], cfg)

    t_max = max(float(df["t"].max()) for _, df in series)
    cp_max = max(float(df["cp"].max()) for _, df in series)
    format_main_axes(
        ax,
        cfg,
        (0.0, pad_limits(0.0, t_max, pad.x_padding)[1]),
        (0.0, pad_limits(0.0, cp_max, pad.y_padding)[1]),
        cfg.labels.temperature_kelvin,
        cfg.labels.heat_capacity,
        legend_loc=cfg.legend.heat_capacity,
        snap_x=False,
    )
    if inset is not None:
        inset_hi = max(e[1] for e in low_ext)
        format_inset(inset, cfg, (0.0, ins.max_temperature),
                     (0.0, pad_limits(0.0, inset_hi, pad.y_padding)[1]))
    return fig


def deviations_figure(series: Series, cfg: Config) -> Figure:
    """Fit deviations for one or more samples on one plot.

    `series` comes from `deviation_series`. With an inset, the lower y-limit
    is lowered so data to the right of the inset's left edge stays above it.
    Both y-ranges always include zero.
    """
    ins, pad = cfg.inset, cfg.layout
    fig, ax = new_figure(cfg)

    t_max = max(float(df["t"].max()) for _, df in series)
    d_min = min(0.0, min(float(df["dev"].min()) for _, df in series))
    d_max = max(0.0, max(float(df["dev"].max()) for _, df in series))
    x_hi = pad_limits(0.0, t_max, pad.x_padding)[1]
    y_lo, y_hi = pad_limits(d_min, d_max, pad.y_padding)

    low = [extrema(df["t"], df["dev"], at_most=ins.max_temperature)
           for _, df in series]
    low_ext = [e for e in low if e is not None]
    inset = add_inset(ax, cfg) if ins.deviations and low_ext else None

    for sample, df in series:
        plot_points(ax, df["t"], df["dev"], sample, cfg)
        if inset is not None:
            plot_points(inset, df["t"], df["dev"], sample, cfg, legend=False,
                        clip=True)

    if inset is not None:
        inset_left = ins.bounds[0] * x_hi
        right = [extrema(df["t"], df["dev"], above=inset_left)
                 for _, df in series]
        right_mins = [e[0] for e in right if e is not None]
        if right_mins:
            y_lo = min(y_lo, clearance_lower_bound(min(right_mins), y_hi,
                                                   ins.clearance))

    format_main_axes(ax, cfg, (0.0, x_hi), (y_lo, y_hi),
                     cfg.labels.temperature_kelvin, cfg.labels.deviation,
                     legend_loc=cfg.legend.deviations, snap_x=False)
    if inset is not None:
        i_lo = min(0.0, min(e[0] for e in low_ext))
        i_hi = max(0.0, max(e[1] for e in low_ext))
        format_inset(inset, cfg, (0.0, ins.max_temperature),
                     pad_limits(i_lo, i_hi, pad.y_padding))
    add_zero_line(cfg, ax, inset)
    return fig


def transition_data(
    sample: Sample, cfg: Config
) -> tuple[pd.DataFrame, pd.DataFrame] | None:
    """A sample's transition points (`t`, `cp`) and spline (`t`, `cp`).

    The two are read separately because their columns can differ in length.
    Returns None unless both have data.
    """
    cols = cfg.columns
    points = sample.columns(t=cols.transition_temperature,
                            cp=cols.transition_heat_capacity)
    spline = sample.columns(t=cols.spline_temperature,
                            cp=cols.spline_heat_capacity)
    if points is None or spline is None or points.empty or spline.empty:
        return None
    return points, spline


def transition_figure(sample: Sample, points: pd.DataFrame,
                      spline: pd.DataFrame, cfg: Config) -> Figure:
    """Transition heat capacity with its spline fit, for one sample."""
    fig, ax = new_figure(cfg)
    plot_points(ax, points["t"], points["cp"], sample, cfg)
    plot_curve(ax, spline["t"], spline["cp"], cfg)

    t = pd.concat([points["t"], spline["t"]])
    cp = pd.concat([points["cp"], spline["cp"]])
    cp_lo, cp_hi = float(cp.min()), float(cp.max())
    format_main_axes(
        ax,
        cfg,
        (float(t.min()), float(t.max())),
        (cp_lo, pad_limits(cp_lo, cp_hi, cfg.layout.y_padding)[1]),
        cfg.labels.temperature_kelvin,
        cfg.labels.transition,
        legend_loc=cfg.legend.transition,
        snap_x=True,
    )
    return fig


def tga_series(samples: Sequence[Sample], cfg: Config) -> Series:
    """Samples with TGA data, as frames with `t` and `mass`."""
    cols = cfg.columns
    return series_with(samples, "TGA", required=False, t=cols.tga_temperature,
                       mass=cols.tga_mass)


def tga_figure(sample: Sample, df: pd.DataFrame, cfg: Config) -> Figure:
    """TGA mass against temperature, for one sample."""
    fig, ax = new_figure(cfg)
    plot_curve(ax, df["t"], df["mass"], cfg,
               color=cfg.style.color_for(sample.index), label=sample.label)

    m_lo, m_hi = float(df["mass"].min()), float(df["mass"].max())
    format_main_axes(
        ax,
        cfg,
        (float(df["t"].min()), float(df["t"].max())),
        (pad_limits(m_lo, m_hi, cfg.layout.y_padding)[0], m_hi),
        cfg.labels.temperature_celsius,
        cfg.labels.mass_percent,
        legend_loc=cfg.legend.tga,
        snap_x=True,
    )
    return fig
