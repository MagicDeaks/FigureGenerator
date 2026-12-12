import math

import numpy as np
import pandas as pd
import pytest
from matplotlib.colors import is_color_like
from matplotlib.mathtext import MathTextParser

import main
from conftest import sample

parser = MathTextParser("path")


def parses(text: str) -> bool:
    try:
        parser.parse(text)
    except ValueError:
        return False
    return True


# pad_limits -----------------------------------------------------------------


@pytest.mark.parametrize(
    ("lo", "hi", "expected"),
    [
        (-2.0, 3.0, (-2.2, 3.3)),  # mixed signs: same as the old multiply
        (1.0, 2.0, (0.9, 2.2)),  # all positive: lower limit moves down
        (-3.0, -1.0, (-3.3, -0.9)),  # all negative: upper limit moves up
        (0.0, 0.0, (0.0, 0.0)),
    ],
)
def test_pad_limits_always_widens(lo, hi, expected):
    got = main.pad_limits(lo, hi, 1.1)
    assert got == pytest.approx(expected)
    assert got[0] <= lo and got[1] >= hi


def test_pad_limits_factor_one_is_identity():
    assert main.pad_limits(-1.5, 2.5, 1.0) == (-1.5, 2.5)


@pytest.mark.parametrize(("lo", "hi"), [(0.0, 0.0), (5.0, 5.0)])
def test_nonsingular_widens_zero_width_range(lo, hi):
    a, b = main.nonsingular(lo, hi)
    assert a < b and math.isfinite(a) and math.isfinite(b)


# extrema ----------------------------------------------------------------------


def test_extrema_does_not_need_sorted_input():
    t = pd.Series([20.0, 3.0, 10.0, 1.0, 30.0])
    v = pd.Series([100.0, 7.0, 9.0, 5.0, -50.0])
    assert main.extrema(t, v, at_most=14.8) == (5.0, 9.0)
    assert main.extrema(t, v, above=15.0) == (-50.0, 100.0)


def test_extrema_single_point_at_threshold_is_included():
    # The old index_of_max + iloc[:idx] dropped this point and returned NaN.
    t = pd.Series([14.8, 20.0, 30.0])
    v = pd.Series([2.0, 3.0, 4.0])
    assert main.extrema(t, v, at_most=14.8) == (2.0, 2.0)


def test_extrema_none_when_nothing_qualifies():
    t = pd.Series([20.0, 30.0])
    assert main.extrema(t, t, at_most=14.8) is None


def test_clearance_lower_bound_puts_region_at_clearance_fraction():
    region_min, y_max = -0.3, 1.0
    lo = main.clearance_lower_bound(region_min, y_max)
    assert (region_min - lo) / (y_max - lo) == pytest.approx(main.INSET_CLEARANCE)


def test_inset_clearance_derived_from_inset_bounds():
    _, y0, _, height = main.INSET_BOUNDS
    assert main.INSET_CLEARANCE == pytest.approx(y0 + height + main.INSET_MARGIN)


# Sample styling -----------------------------------------------------------------


def test_styles_cycle_past_the_palette_with_valid_colours():
    df = pd.DataFrame()
    styles = [sample(i, df) for i in range(25)]
    assert all(is_color_like(s.color) and s.color for s in styles)
    assert all(s.marker for s in styles)
    # The first nine samples all look different.
    assert len({(s.marker, s.color) for s in styles[:9]}) == 9


def test_style_depends_only_on_sheet_index():
    a = sample(3, pd.DataFrame(), "A")
    b = sample(3, pd.DataFrame(), "B")
    assert (a.marker, a.color) == (b.marker, b.color)


# Labels -------------------------------------------------------------------------


@pytest.mark.parametrize(
    "name",
    ["Gd_2O_3⋅0.96H_2O HP", "SmOHCO_3", "50% Sm", "#1 & #2", "cost $5", "H_{2}O"],
)
def test_mathtext_label_is_valid(name):
    label = main.mathtext_label(name)
    assert label.startswith("$") and parses(label)


def test_mathtext_label_escapes_spaces_and_keeps_subscripts():
    assert main.mathtext_label("Gd_2O_3 HP") == r"$\mathrm{Gd_2O_3\ HP}$"


@pytest.mark.parametrize("name", ["trailing_", "a^^b", "open{brace"])
def test_mathtext_label_falls_back_to_plain_text(name):
    assert main.mathtext_label(name) == name


@pytest.mark.parametrize(
    "label",
    [
        main.T_KELVIN_LABEL,
        main.HEAT_CAPACITY_LABEL,
        main.DEVIATION_LABEL,
        main.TRANSITION_LABEL,
        main.T_CELSIUS_LABEL,
        main.MASS_PERCENT_LABEL,
    ],
)
def test_axis_labels_parse(label):
    assert parses(label)


# File names -------------------------------------------------------------------


@pytest.mark.parametrize(
    ("name", "slug"),
    [
        ("Gd_2O_3⋅0.96H_2O HP", "Gd_2O_3_0.96H_2O_HP"),
        ("a/b\\c:d", "a_b_c_d"),
        ("...", "sheet"),
    ],
)
def test_slugify(name, slug):
    assert main.slugify(name) == slug


def test_make_samples_gives_unique_slugs():
    df = pd.DataFrame()
    samples = main.make_samples({"A B": df, "A_B": df, "a b": df})
    assert [s.slug for s in samples] == ["A_B", "A_B_2", "a_b_3"]
    assert [s.index for s in samples] == [0, 1, 2]


# Sample.columns -------------------------------------------------------------------


def test_columns_missing_returns_none():
    s = sample(0, pd.DataFrame({"A": [1.0]}))
    assert s.columns("A", "B") is None


def test_columns_drops_incomplete_and_non_numeric_rows():
    df = pd.DataFrame({
        "A": [1.0, 2.0, np.nan, 4.0, 5.0],
        "B": [10.0, "n/a", 30.0, 40.0, None],
    })
    got = sample(0, df).columns("A", "B")
    assert got is not None
    assert got["A"].tolist() == [1.0, 4.0]
    assert got["B"].tolist() == [10.0, 40.0]
