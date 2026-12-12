"""Legend labels and file names derived from sheet names."""

from __future__ import annotations

import re

from matplotlib.mathtext import MathTextParser

_MATHTEXT_ESCAPES = {"$": r"\$", "%": r"\%", "#": r"\#", " ": r"\ "}
_parser = MathTextParser("path")


def is_valid_mathtext(text: str) -> bool:
    try:
        _parser.parse(text)
    except ValueError:
        return False
    return True


def mathtext_label(name: str) -> str:
    """Return a legend label for a sheet name.

    `_` and `^` are kept so names like ``Gd_2O_3`` render with subscripts.
    Characters with special meaning in mathtext are escaped. If the result
    still isn't valid mathtext (e.g. a trailing ``_``), the plain name is used.
    """
    body = "".join(_MATHTEXT_ESCAPES.get(ch, ch) for ch in name)
    label = rf"$\mathrm{{{body}}}$"
    if is_valid_mathtext(label):
        return label
    return name.replace("$", r"\$")


def slugify(name: str) -> str:
    """Turn a sheet name into a safe file-name fragment."""
    slug = re.sub(r"[^A-Za-z0-9._-]+", "_", name).strip("._")
    return slug or "sheet"
