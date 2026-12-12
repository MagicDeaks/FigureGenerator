"""Build every enabled figure and save it."""

from __future__ import annotations

import logging
from collections.abc import Sequence
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.figure import Figure

from figure_generator.config import Config
from figure_generator.data import Sample
from figure_generator.figures import (
    deviation_series,
    deviations_figure,
    heat_capacity_figure,
    transition_data,
    transition_figure,
    tga_figure,
    tga_series,
)

log = logging.getLogger("figure_generator")


def save_figure(fig: Figure, out_dir: Path, stem: str, fmt: str) -> Path:
    path = out_dir / f"{stem}.{fmt}"
    fig.savefig(path, format=fmt)
    plt.close(fig)
    log.info("Figure saved to: %s", path)
    return path


def generate_figures(samples: Sequence[Sample], cfg: Config) -> list[Path]:
    """Write each enabled figure to `cfg.output.directory`; return the paths."""
    out_dir = Path(cfg.output.directory)
    out_dir.mkdir(parents=True, exist_ok=True)
    fmt = cfg.output.format
    enabled = cfg.figures
    saved: list[Path] = []

    with plt.style.context(cfg.style_path):
        if enabled.heat_capacity:
            fig = heat_capacity_figure(samples, cfg)
            if fig is not None:
                saved.append(save_figure(fig, out_dir, "heat_capacity", fmt))

        if enabled.deviations:
            series = deviation_series(samples, cfg)
            if series and enabled.dev_split:
                for sample, df in series:
                    fig = deviations_figure([(sample, df)], cfg)
                    saved.append(save_figure(fig, out_dir,
                                             f"deviations_{sample.slug}", fmt))
            elif series:
                fig = deviations_figure(series, cfg)
                saved.append(save_figure(fig, out_dir, "deviations", fmt))

        if enabled.transition:
            for sample in samples:
                found = transition_data(sample, cfg)
                if found is None:
                    log.info("Transition: skipping '%s' (no transition and "
                             "spline data)", sample.name)
                    continue
                fig = transition_figure(sample, *found, cfg)
                saved.append(save_figure(fig, out_dir,
                                         f"transition_{sample.slug}", fmt))

        if enabled.tga:
            for sample, df in tga_series(samples, cfg):
                fig = tga_figure(sample, df, cfg)
                saved.append(save_figure(fig, out_dir, f"tga_{sample.slug}",
                                         fmt))

    if not saved:
        log.warning("No figures were produced.")
    return saved
