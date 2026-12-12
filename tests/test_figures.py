"""The figure builders, checked on synthetic data."""

import math

import numpy as np
import pandas as pd
import pytest

from conftest import COLS, heat_capacity_frame, sample
from figure_generator.config import Config
from figure_generator.figures import (
    deviation_series,
    deviations_figure,
    heat_capacity_figure,
    transition_figure,
    tga_figure,
)

pytestmark = pytest.mark.usefixtures("style")


def main_axes(fig):
    return fig.axes[0]


def inset_of(fig):
    children = main_axes(fig).child_axes
    return children[0] if children else None


def devs(cfg, *frames):
    return deviation_series([sample(i, df) for i, df in enumerate(frames)], cfg)


def assert_inside(ax, t, v):
    x_lo, x_hi = ax.get_xlim()
    y_lo, y_hi = ax.get_ylim()
    assert x_lo <= min(t) and max(t) <= x_hi
    assert y_lo <= min(v) and max(v) <= y_hi


def finite_limits(ax):
    return all(math.isfinite(x) for x in (*ax.get_xlim(), *ax.get_ylim()))


def point_lines(ax):
    return [ln for ln in ax.get_lines() if ln.get_marker() != "None"]


# Heat capacity ----------------------------------------------------------------


def test_heat_capacity_handles_more_samples_than_the_palette(cfg):
    samples = [sample(i, heat_capacity_frame()) for i in range(12)]
    fig = heat_capacity_figure(samples, cfg)
    assert len(main_axes(fig).get_legend().get_texts()) == 12


def test_heat_capacity_top_is_padded_above_data(cfg):
    df = heat_capacity_frame()
    fig = heat_capacity_figure([sample(0, df)], cfg)
    top = main_axes(fig).get_ylim()[1]
    assert top >= df[COLS.measured_heat_capacity].max() * cfg.layout.y_padding


def test_heat_capacity_no_inset_without_low_temperature_data(cfg):
    fig = heat_capacity_figure([sample(0, heat_capacity_frame(t_min=50.0))], cfg)
    assert inset_of(fig) is None


def test_heat_capacity_inset_can_be_turned_off(cfg):
    cfg = cfg.override({"inset.heat_capacity": False})
    fig = heat_capacity_figure([sample(0, heat_capacity_frame())], cfg)
    assert inset_of(fig) is None


def test_heat_capacity_inset_with_one_low_point(cfg):
    df = heat_capacity_frame(t_min=14.0, n=40)  # only the first point <= 14.8
    inset = inset_of(heat_capacity_figure([sample(0, df)], cfg))
    assert inset is not None and finite_limits(inset)


def test_heat_capacity_without_smoothed_columns(cfg):
    df = heat_capacity_frame().drop(
        columns=[COLS.smoothed_temperature, COLS.smoothed_heat_capacity])
    assert heat_capacity_figure([sample(0, df)], cfg) is not None


def test_heat_capacity_skips_sheets_without_columns(cfg, caplog):
    good = sample(0, heat_capacity_frame())
    tga_only = sample(1, pd.DataFrame({COLS.tga_temperature: [1.0],
                                       COLS.tga_mass: [2.0]}))
    assert heat_capacity_figure([good, tga_only], cfg) is not None
    assert "skipping 'Sample 1'" in caplog.text


def test_heat_capacity_none_when_no_sheet_has_data(cfg):
    assert heat_capacity_figure([sample(0, pd.DataFrame({"x": [1.0]}))], cfg) is None


def test_custom_column_names(cfg):
    df = heat_capacity_frame().rename(columns={
        COLS.measured_temperature: "T (K)", COLS.measured_heat_capacity: "Cp"})
    cfg = cfg.override({"columns.measured_temperature": "T (K)",
                        "columns.measured_heat_capacity": "Cp"})
    assert heat_capacity_figure([sample(0, df)], cfg) is not None


# Deviations -------------------------------------------------------------------


@pytest.mark.parametrize("sign", [1.0, -1.0])
def test_deviations_one_signed_data_stays_inside_limits(cfg, sign):
    # The original code multiplied limits by the padding, which pulled the
    # lower limit up for all-positive data (and the upper limit down).
    df = heat_capacity_frame()
    t = df[COLS.measured_temperature]
    df[COLS.fit_deviations] = sign * (1.0 + np.abs(np.sin(t)))
    ax = main_axes(deviations_figure(devs(cfg, df), cfg))
    assert_inside(ax, t, df[COLS.fit_deviations])
    y_lo, y_hi = ax.get_ylim()
    assert y_lo <= 0.0 <= y_hi  # the zero line is always visible


def test_deviations_single_low_point_gives_finite_inset(cfg):
    df = heat_capacity_frame(t_min=14.0, n=40)
    inset = inset_of(deviations_figure(devs(cfg, df), cfg))
    assert inset is not None and finite_limits(inset)


def test_deviations_constant_zero_data_is_not_singular(cfg):
    df = heat_capacity_frame()
    df[COLS.fit_deviations] = 0.0
    fig = deviations_figure(devs(cfg, df), cfg)
    for ax in (main_axes(fig), inset_of(fig)):
        lo, hi = ax.get_ylim()
        assert lo < hi


def test_deviations_unsorted_data_matches_sorted(cfg):
    df = heat_capacity_frame()
    shuffled = df.sample(frac=1.0, random_state=1).reset_index(drop=True)
    a = deviations_figure(devs(cfg, df), cfg)
    b = deviations_figure(devs(cfg, shuffled), cfg)
    assert main_axes(a).get_ylim() == main_axes(b).get_ylim()
    assert inset_of(a).get_ylim() == inset_of(b).get_ylim()


def test_deviations_inset_can_be_turned_off(cfg):
    cfg = cfg.override({"inset.deviations": False})
    fig = deviations_figure(devs(cfg, heat_capacity_frame()), cfg)
    assert inset_of(fig) is None


def test_deviations_no_inset_without_low_temperature_data(cfg):
    fig = deviations_figure(devs(cfg, heat_capacity_frame(t_min=50.0)), cfg)
    assert inset_of(fig) is None


@pytest.mark.parametrize("bounds", [None, (0.55, 0.05, 0.4, 0.3)])
def test_deviations_data_right_of_inset_stays_above_it(cfg, bounds):
    if bounds:
        cfg = cfg.override({"inset.bounds": bounds})
    df = heat_capacity_frame(deviation_scale=0.5)
    t = df[COLS.measured_temperature]
    df.loc[t > 250, COLS.fit_deviations] = -0.8  # would collide with the inset
    fig = deviations_figure(devs(cfg, df), cfg)
    ax = main_axes(fig)
    x0, y0, w, h = cfg.inset.bounds
    x_lo, x_hi = ax.get_xlim()
    y_lo, y_hi = ax.get_ylim()
    right = df[t > x_lo + x0 * (x_hi - x_lo)][COLS.fit_deviations]
    assert (right.min() - y_lo) / (y_hi - y_lo) > y0 + h


def test_combined_deviations_do_not_depend_on_sheet_order(cfg):
    short = heat_capacity_frame(t_max=100.0, deviation_scale=2.0)
    long = heat_capacity_frame(t_max=300.0, deviation_scale=0.5)
    a = main_axes(deviations_figure(devs(cfg, short, long), cfg))
    b = main_axes(deviations_figure(devs(cfg, long, short), cfg))
    assert a.get_ylim() == b.get_ylim() and a.get_xlim() == b.get_xlim()


def test_deviation_colours_match_sheet_position_when_a_sheet_is_skipped(cfg):
    no_deviations = heat_capacity_frame().drop(columns=[COLS.fit_deviations])
    samples = [sample(0, no_deviations), sample(1, heat_capacity_frame())]
    fig = deviations_figure(deviation_series(samples, cfg), cfg)
    line = point_lines(main_axes(fig))[0]
    assert line.get_color() == cfg.style.colors[1]
    assert line.get_marker() == cfg.style.markers[1]


def test_custom_markers_colours_and_legend(cfg):
    cfg = cfg.override({"style.markers": ["s"], "style.colors": ["red"],
                        "legend.deviations": "lower left"})
    fig = deviations_figure(devs(cfg, heat_capacity_frame(),
                                 heat_capacity_frame()), cfg)
    lines = point_lines(main_axes(fig))
    assert {ln.get_marker() for ln in lines} == {"s"}
    assert {ln.get_color() for ln in lines} == {"red"}
    fig.canvas.draw()
    legend = main_axes(fig).get_legend().get_window_extent()
    axes = main_axes(fig).get_window_extent()
    assert legend.x1 < axes.x0 + axes.width / 2  # left half
    assert legend.y1 < axes.y0 + axes.height / 2  # bottom half


def test_custom_figure_size(cfg):
    cfg = cfg.override({"layout.width": 3.25, "layout.height": 2.5})
    fig = deviations_figure(devs(cfg, heat_capacity_frame()), cfg)
    assert tuple(fig.get_size_inches()) == (3.25, 2.5)


def test_legend_lists_each_sample_once(cfg):
    fig = deviations_figure(devs(cfg, heat_capacity_frame(),
                                 heat_capacity_frame()), cfg)
    texts = [t.get_text() for t in main_axes(fig).get_legend().get_texts()]
    assert texts == [r"$\mathrm{Sample\ 0}$", r"$\mathrm{Sample\ 1}$"]


# Transition and TGA -----------------------------------------------------------


def test_transition_limits_cover_points_and_spline(cfg):
    points = pd.DataFrame({"t": [5.0, 6.0, 7.0, 12.0], "cp": [0.5, 2.0, 1.0, 0.2]})
    spline = pd.DataFrame({"t": np.linspace(5.5, 10.0, 20),
                           "cp": np.linspace(0.4, 1.5, 20)})
    fig = transition_figure(sample(0, pd.DataFrame()), points, spline, cfg)
    ax = main_axes(fig)
    assert_inside(ax, points["t"], points["cp"])
    assert_inside(ax, spline["t"], spline["cp"])


def test_tga_limits_and_labels(cfg):
    df = pd.DataFrame({"t": np.linspace(25.0, 800.0, 50),
                       "mass": np.linspace(100.0, 60.0, 50)})
    ax = main_axes(tga_figure(sample(0, df), df, cfg))
    assert_inside(ax, df["t"], df["mass"])
    assert ax.get_ylim()[0] <= 60.0 * 0.9
    assert ax.get_xlabel() == Config().labels.temperature_celsius


def test_custom_axis_label(cfg):
    cfg = cfg.override({"labels.mass_percent": "Mass (%)"})
    df = pd.DataFrame({"t": [25.0, 800.0], "mass": [100.0, 60.0]})
    assert main_axes(tga_figure(sample(0, df), df, cfg)).get_ylabel() == "Mass (%)"
