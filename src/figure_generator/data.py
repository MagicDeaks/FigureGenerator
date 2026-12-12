"""Reading the workbook and pulling clean numeric columns out of each sheet."""

from __future__ import annotations

import logging
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from figure_generator.labels import mathtext_label, slugify

log = logging.getLogger("figure_generator")


@dataclass(frozen=True, eq=False)
class Sample:
    """One sheet of the workbook. `index` is its position, which sets its style."""

    index: int
    name: str
    slug: str
    data: pd.DataFrame

    @property
    def label(self) -> str:
        return mathtext_label(self.name)

    def missing(self, *columns: str) -> list[str]:
        return [c for c in columns if c not in self.data.columns]

    def columns(self, **columns: str) -> pd.DataFrame | None:
        """Return sheet columns as numbers, renamed to the keyword names.

        ``sample.columns(t="Measured Temperature")`` gives a frame with a
        ``t`` column. Rows missing any value, or holding text, are dropped.
        Returns None if a column is missing from the sheet; the frame may be
        empty if no row is complete.
        """
        if self.missing(*columns.values()):
            return None
        numeric = (
            self.data[list(columns.values())]
            .apply(pd.to_numeric, errors="coerce")
            .set_axis(list(columns), axis=1)
        )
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
    samples: Sequence[Sample], figure: str, *, required: bool = True,
    **columns: str,
) -> list[tuple[Sample, pd.DataFrame]]:
    """Collect samples with usable data in the given columns.

    Skipped samples are logged as warnings when the figure needs every sheet
    (`required`), or as info when the columns are optional per sheet.
    """
    level = logging.WARNING if required else logging.INFO
    found: list[tuple[Sample, pd.DataFrame]] = []
    for sample in samples:
        df = sample.columns(**columns)
        if df is None:
            missing = ", ".join(sample.missing(*columns.values()))
            log.log(level, "%s: skipping '%s' (missing %s)", figure,
                    sample.name, missing)
        elif df.empty:
            log.log(level, "%s: skipping '%s' (no complete rows)", figure,
                    sample.name)
        else:
            found.append((sample, df))
    return found
