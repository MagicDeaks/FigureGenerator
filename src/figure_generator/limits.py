"""Axis-limit arithmetic."""

from __future__ import annotations

import matplotlib.transforms as mtransforms
import pandas as pd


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


def clearance_lower_bound(region_min: float, y_max: float,
                          clearance: float) -> float:
    """Lower y-limit that puts `region_min` at the `clearance` axes fraction."""
    return (region_min - clearance * y_max) / (1.0 - clearance)
