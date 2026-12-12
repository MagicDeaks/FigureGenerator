"""Drawing and formatting helpers shared by every figure."""

from __future__ import annotations

from collections.abc import Callable

import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
import numpy as np
import pandas as pd
from matplotlib.axes import Axes
from matplotlib.figure import Figure

from figure_generator.config import Config
from figure_generator.data import Sample
from figure_generator.limits import nonsingular


def new_figure(cfg: Config) -> tuple[Figure, Axes]:
    fig, ax = plt.subplots(figsize=cfg.figsize, layout="constrained")
    return fig, ax


def plot_points(ax: Axes, t: pd.Series, v: pd.Series, sample: Sample,
                cfg: Config, *, legend: bool = True,
                clip: bool = False) -> None:
    ax.plot(
        t,
        v,
        linestyle="none",
        marker=cfg.style.marker_for(sample.index),
        color=cfg.style.color_for(sample.index),
        zorder=5,
        clip_on=clip,
        label=sample.label if legend else None,
    )


def plot_curve(ax: Axes, t: pd.Series, v: pd.Series, cfg: Config, *,
               color: str | None = None, label: str | None = None) -> None:
    ax.plot(t, v, linestyle="-", linewidth=cfg.layout.line_width,
            color=color or cfg.style.curve_color, marker="None", zorder=2,
            label=label)


def snap_to_ticks(ax: Axes, *, x: bool, y: bool, x_ticks: int,
                  y_ticks: int) -> None:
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


def legend_anchor(loc: str, offset: float) -> tuple[float, float] | None:
    """Where to pin a legend so it sits `offset` in from the named corner."""
    if loc == "best":
        return None
    vertical, _, horizontal = loc.partition(" ")
    if vertical in ("left", "right"):  # not a valid loc, but be forgiving
        vertical, horizontal = "center", vertical
    y = {"upper": 1 - offset, "lower": offset, "center": 0.5}[vertical]
    x = {"left": offset, "right": 1 - offset, "center": 0.5, "": 0.5}[horizontal]
    return (x, y)


def add_legend(ax: Axes, loc: str, cfg: Config) -> None:
    ax.legend(loc=loc, bbox_to_anchor=legend_anchor(loc, cfg.legend.offset),
              frameon=cfg.legend.frame, fontsize=cfg.legend.font_size)


def format_main_axes(
    ax: Axes,
    cfg: Config,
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
    comes from the x padding; transition and TGA figures snap both.
    """
    ax.set_xlim(*nonsingular(*xlim))
    ax.set_ylim(*nonsingular(*ylim))
    n = cfg.layout.major_ticks
    snap_to_ticks(ax, x=snap_x, y=True, x_ticks=n, y_ticks=n)
    remove_overlapping_ticks(ax)
    ax.set_xlabel(x_label)
    ax.set_ylabel(y_label)
    add_legend(ax, legend_loc, cfg)


def add_inset(ax: Axes, cfg: Config) -> Axes:
    x0, y0, w, h = cfg.inset.bounds
    return ax.inset_axes((x0, y0, w, h))


def format_inset(inset: Axes, cfg: Config, xlim: tuple[float, float],
                 ylim: tuple[float, float]) -> None:
    inset.set_xlim(*nonsingular(*xlim))
    inset.set_ylim(*nonsingular(*ylim))

    inset.yaxis.tick_right()
    inset.yaxis.set_label_position("right")
    inset.spines["top"].set_visible(False)
    inset.spines["left"].set_visible(False)
    inset.tick_params(axis="both", which="both", direction="in", top=False,
                      left=False, right=True, bottom=True,
                      labelsize=cfg.inset.label_size)

    snap_to_ticks(inset, x=True, y=True, x_ticks=cfg.inset.x_ticks,
                  y_ticks=cfg.inset.y_ticks)
    remove_overlapping_ticks(inset, keep_x_min=True, keep_y_max=True)


def add_zero_line(cfg: Config, *axes: Axes | None) -> None:
    for ax in axes:
        if ax is not None:
            ax.axhline(0, linestyle="-", linewidth=cfg.layout.line_width,
                       color=cfg.style.curve_color, zorder=2)
