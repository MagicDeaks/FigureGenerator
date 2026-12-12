import math

import numpy as np
import pandas as pd
import pytest

import main
from conftest import heat_capacity_frame, sample

pytestmark = pytest.mark.usefixtures("style")
OPTS = main.PlotOptions()


def main_axes(fig):
    return fig.axes[0]


def inset_of(fig):
    children = main_axes(fig).child_axes
    return children[0] if children else None


def deviation_series(*frames):
    samples = [sample(i, df) for i, df in enumerate(frames)]
    return main.series_with(samples, main.MEASURED_T, main.FIT_DEVIATIONS,
                            figure="test")


def assert_inside(ax, t, v):
    x_lo, x_hi = ax.get_xlim()
    y_lo, y_hi = ax.get_ylim()
    assert x_lo <= min(t) and max(t) <= x_hi
    assert y_lo <= min(v) and max(v) <= y_hi


def finite_limits(ax):
    return all(math.isfinite(x) for x in (*ax.get_xlim(), *ax.get_ylim()))


# Heat capacity ----------------------------------------------------------------


def test_heat_capacity_handles_more_samples_than_the_palette():
    samples = [sample(i, heat_capacity_frame()) for i in range(12)]
    fig = main.heat_capacity_figure(samples, OPTS)
    assert fig is not None
    assert len(main_axes(fig).get_legend().get_texts()) == 12


def test_heat_capacity_top_is_padded_above_data():
    df = heat_capacity_frame()
    fig = main.heat_capacity_figure([sample(0, df)], OPTS)
    top = main_axes(fig).get_ylim()[1]
    assert top >= df[main.MEASURED_CP].max() * OPTS.y_pad


def test_heat_capacity_no_inset_without_low_temperature_data():
    df = heat_capacity_frame(t_min=50.0)
    fig = main.heat_capacity_figure([sample(0, df)], OPTS)
    assert inset_of(fig) is None


def test_heat_capacity_inset_with_one_low_point():
    df = heat_capacity_frame(t_min=14.0, n=40)  # only the first point <= 14.8
    fig = main.heat_capacity_figure([sample(0, df)], OPTS)
    inset = inset_of(fig)
    assert inset is not None and finite_limits(inset)


def test_heat_capacity_without_smoothed_columns():
    df = heat_capacity_frame().drop(columns=[main.SMOOTHED_T, main.SMOOTHED_CP])
    assert main.heat_capacity_figure([sample(0, df)], OPTS) is not None


def test_heat_capacity_skips_sheets_without_columns(caplog):
    good = sample(0, heat_capacity_frame())
    tga_only = sample(1, pd.DataFrame({main.TGA_T: [1.0], main.TGA_MASS: [2.0]}))
    fig = main.heat_capacity_figure([good, tga_only], OPTS)
    assert fig is not None
    assert "skipping 'Sample 1'" in caplog.text


def test_heat_capacity_none_when_no_sheet_has_data():
    empty = sample(0, pd.DataFrame({"x": [1.0]}))
    assert main.heat_capacity_figure([empty], OPTS) is None


# Deviations -------------------------------------------------------------------


@pytest.mark.parametrize("sign", [1.0, -1.0])
def test_deviations_one_signed_data_stays_inside_limits(sign):
    # The old code multiplied limits by the padding, which pulled the lower
    # limit up for all-positive data (and the upper limit down for negative).
    df = heat_capacity_frame()
    df[main.FIT_DEVIATIONS] = sign * (1.0 + np.abs(np.sin(df[main.MEASURED_T])))
    fig = main.deviations_figure(deviation_series(df), OPTS)
    ax = main_axes(fig)
    assert_inside(ax, df[main.MEASURED_T], df[main.FIT_DEVIATIONS])
    y_lo, y_hi = ax.get_ylim()
    assert y_lo <= 0.0 <= y_hi  # the zero line is always visible


def test_deviations_single_low_point_gives_finite_inset():
    df = heat_capacity_frame(t_min=14.0, n=40)
    fig = main.deviations_figure(deviation_series(df), OPTS)
    inset = inset_of(fig)
    assert inset is not None and finite_limits(inset)


def test_deviations_constant_zero_data_is_not_singular():
    df = heat_capacity_frame()
    df[main.FIT_DEVIATIONS] = 0.0
    fig = main.deviations_figure(deviation_series(df), OPTS)
    for ax in (main_axes(fig), inset_of(fig)):
        lo, hi = ax.get_ylim()
        assert lo < hi


def test_deviations_unsorted_data_matches_sorted():
    df = heat_capacity_frame()
    shuffled = df.sample(frac=1.0, random_state=1).reset_index(drop=True)
    a = main.deviations_figure(deviation_series(df), OPTS)
    b = main.deviations_figure(deviation_series(shuffled), OPTS)
    assert main_axes(a).get_ylim() == main_axes(b).get_ylim()
    assert inset_of(a).get_ylim() == inset_of(b).get_ylim()


def test_deviations_respects_make_inset():
    opts = main.PlotOptions(make_inset=False)
    fig = main.deviations_figure(deviation_series(heat_capacity_frame()), opts)
    assert inset_of(fig) is None


def test_deviations_no_inset_without_low_temperature_data():
    df = heat_capacity_frame(t_min=50.0)
    fig = main.deviations_figure(deviation_series(df), OPTS)
    assert inset_of(fig) is None


def test_deviations_data_right_of_inset_stays_above_it():
    df = heat_capacity_frame(deviation_scale=0.5)
    # A dip to the right of the inset would collide with it.
    df.loc[df[main.MEASURED_T] > 250, main.FIT_DEVIATIONS] = -0.8
    fig = main.deviations_figure(deviation_series(df), OPTS)
    ax = main_axes(fig)
    x_lo, x_hi = ax.get_xlim()
    y_lo, y_hi = ax.get_ylim()
    inset_left = x_lo + main.INSET_BOUNDS[0] * (x_hi - x_lo)
    inset_top = main.INSET_BOUNDS[1] + main.INSET_BOUNDS[3]
    right = df[df[main.MEASURED_T] > inset_left][main.FIT_DEVIATIONS]
    assert (right.min() - y_lo) / (y_hi - y_lo) > inset_top


def test_combined_deviations_do_not_depend_on_sheet_order():
    short = heat_capacity_frame(t_max=100.0, deviation_scale=2.0)
    long = heat_capacity_frame(t_max=300.0, deviation_scale=0.5)
    a = main.deviations_figure(deviation_series(short, long), OPTS)
    b = main.deviations_figure(deviation_series(long, short), OPTS)
    assert main_axes(a).get_ylim() == main_axes(b).get_ylim()
    assert main_axes(a).get_xlim() == main_axes(b).get_xlim()


def test_deviation_colours_match_sheet_position_when_a_sheet_is_skipped():
    no_deviations = heat_capacity_frame().drop(columns=[main.FIT_DEVIATIONS])
    samples = [sample(0, no_deviations), sample(1, heat_capacity_frame())]
    series = main.series_with(samples, main.MEASURED_T, main.FIT_DEVIATIONS,
                              figure="test")
    fig = main.deviations_figure(series, OPTS)
    points = [ln for ln in main_axes(fig).get_lines() if ln.get_marker() != "None"]
    assert points[0].get_color() == main.COLORS[1]
    assert points[0].get_marker() == main.MARKERS[1]


def test_legend_lists_each_sample_once():
    frames = [heat_capacity_frame(), heat_capacity_frame()]
    fig = main.deviations_figure(deviation_series(*frames), OPTS)
    texts = [t.get_text() for t in main_axes(fig).get_legend().get_texts()]
    assert texts == [main.mathtext_label("Sample 0"),
                     main.mathtext_label("Sample 1")]


# Transition and TGA -----------------------------------------------------------


def test_transition_limits_cover_points_and_spline():
    points = pd.DataFrame({main.TRANSITION_T: [5.0, 6.0, 7.0, 12.0],
                           main.TRANSITION_CP: [0.5, 2.0, 1.0, 0.2]})
    spline = pd.DataFrame({main.SPLINE_T: np.linspace(5.5, 10.0, 20),
                           main.SPLINE_CP: np.linspace(0.4, 1.5, 20)})
    fig = main.transition_figure(sample(0, pd.DataFrame()), points, spline, OPTS)
    ax = main_axes(fig)
    assert_inside(ax, points[main.TRANSITION_T], points[main.TRANSITION_CP])
    assert_inside(ax, spline[main.SPLINE_T], spline[main.SPLINE_CP])


def test_tga_limits_and_labels():
    df = pd.DataFrame({main.TGA_T: np.linspace(25.0, 800.0, 50),
                       main.TGA_MASS: np.linspace(100.0, 60.0, 50)})
    fig = main.tga_figure(sample(0, df), df, OPTS)
    ax = main_axes(fig)
    assert_inside(ax, df[main.TGA_T], df[main.TGA_MASS])
    assert ax.get_ylim()[0] <= 60.0 * 0.9
    assert ax.get_xlabel() == main.T_CELSIUS_LABEL
