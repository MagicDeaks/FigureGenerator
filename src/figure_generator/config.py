"""Settings for every figure, loaded from a TOML file.

The defaults below are the built-in configuration; `config.toml` at the repo
root repeats them with comments and is loaded automatically when present.
Command-line options override both.
"""

from __future__ import annotations

import tomllib
from collections.abc import Mapping
from dataclasses import dataclass, field, fields, replace
from pathlib import Path
from typing import Any

from matplotlib.colors import is_color_like
from matplotlib.markers import MarkerStyle

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG_PATH = REPO_ROOT / "config.toml"
DEFAULT_STYLE_PATH = REPO_ROOT / "style.mplstyle"

OUTPUT_FORMATS = ("svg", "pdf", "png", "jpg")
LEGEND_LOCATIONS = (
    "best",
    "upper left",
    "upper right",
    "lower left",
    "lower right",
    "upper center",
    "lower center",
    "center left",
    "center right",
    "center",
)


class ConfigError(ValueError):
    """A configuration file or override is invalid."""


@dataclass(frozen=True)
class OutputConfig:
    directory: str = "./figures"
    format: str = "svg"


@dataclass(frozen=True)
class FiguresConfig:
    heat_capacity: bool = True
    deviations: bool = True
    dev_split: bool = True
    transition: bool = False
    tga: bool = False


@dataclass(frozen=True)
class LayoutConfig:
    width: float = 5.0
    height: float = 3.5
    x_padding: float = 1.05
    y_padding: float = 1.1
    major_ticks: int = 7
    line_width: float = 0.7


@dataclass(frozen=True)
class InsetConfig:
    heat_capacity: bool = True
    deviations: bool = True
    max_temperature: float = 14.8
    bounds: tuple[float, ...] = (0.50, 0.10, 0.40, 0.40)
    margin: float = 0.10
    x_ticks: int = 8
    y_ticks: int = 5
    label_size: float = 8.0

    @property
    def clearance(self) -> float:
        """Axes fraction that data right of the inset's left edge stays above."""
        return self.bounds[1] + self.bounds[3] + self.margin


@dataclass(frozen=True)
class LegendConfig:
    heat_capacity: str = "upper left"
    deviations: str = "upper right"
    transition: str = "upper right"
    tga: str = "upper right"
    offset: float = 0.05
    font_size: float = 8.0
    frame: bool = False


@dataclass(frozen=True)
class StyleConfig:
    # Stored absolute; a relative path in a config file is resolved against
    # that file's directory when it is loaded.
    mplstyle: str = str(DEFAULT_STYLE_PATH)
    markers: tuple[str, ...] = ("o", "v", "D", "^", "s", "*", "p", "h", "<", ">")
    colors: tuple[str, ...] = (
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
    curve_color: str = "black"

    def marker_for(self, index: int) -> str:
        return self.markers[index % len(self.markers)]

    def color_for(self, index: int) -> str:
        return self.colors[index % len(self.colors)]


_CP_UNITS = r"\mathrm{J\cdot K^{-1}\!\!\cdot mol^{-1}}"


@dataclass(frozen=True)
class LabelsConfig:
    temperature_kelvin: str = r"$T\,/\,\mathrm{K}$"
    heat_capacity: str = rf"$C_{{p,\mathrm{{m}}}}\,/\,({_CP_UNITS})$"
    deviation: str = (
        r"$100\,(C_{p,\mathrm{m}} - C_{p,\mathrm{fit}})\,/\,C_{p,\mathrm{fit}}$"
    )
    transition: str = (
        rf"$(C_{{p,\mathrm{{m}}}} - C_{{p,\mathrm{{lattice}}}})\,/\,({_CP_UNITS})$"
    )
    temperature_celsius: str = r"$T\,/\,^{\circ}\mathrm{C}$"
    mass_percent: str = r"$\mathrm{Mass}\,/\,\%$"


@dataclass(frozen=True)
class ColumnsConfig:
    measured_temperature: str = "Measured Temperature"
    measured_heat_capacity: str = "Measured Heat Capacity"
    smoothed_temperature: str = "Smoothed Temperature"
    smoothed_heat_capacity: str = "Smoothed Heat Capacity"
    fit_deviations: str = "Fit Deviations"
    transition_temperature: str = "Transition Temperature"
    transition_heat_capacity: str = "Transition Heat Capacity"
    spline_temperature: str = "Spline Temperature"
    spline_heat_capacity: str = "Spline Heat Capacity"
    tga_temperature: str = "TGA Temperature"
    tga_mass: str = "TGA Mass Loss"


@dataclass(frozen=True)
class Config:
    output: OutputConfig = field(default_factory=OutputConfig)
    figures: FiguresConfig = field(default_factory=FiguresConfig)
    layout: LayoutConfig = field(default_factory=LayoutConfig)
    inset: InsetConfig = field(default_factory=InsetConfig)
    legend: LegendConfig = field(default_factory=LegendConfig)
    style: StyleConfig = field(default_factory=StyleConfig)
    labels: LabelsConfig = field(default_factory=LabelsConfig)
    columns: ColumnsConfig = field(default_factory=ColumnsConfig)

    @property
    def figsize(self) -> tuple[float, float]:
        return (self.layout.width, self.layout.height)

    @property
    def style_path(self) -> Path:
        return Path(self.style.mplstyle)

    def override(self, changes: Mapping[str, Any]) -> Config:
        """Return a copy with `{"section.key": value}` changes applied."""
        by_section: dict[str, dict[str, Any]] = {}
        for dotted, value in changes.items():
            section, _, key = dotted.partition(".")
            by_section.setdefault(section, {})[key] = value
        return _build(by_section, base=self)

    def validate(self) -> None:
        errors = list(_problems(self))
        if errors:
            raise ConfigError("invalid configuration:\n  " + "\n  ".join(errors))


SECTIONS = tuple(f.name for f in fields(Config))


def load_config(path: str | Path | None = None) -> Config:
    """Load a config file, falling back to built-in defaults.

    With no path, `config.toml` at the repo root is used if it exists. Keys
    left out of the file keep their default values.
    """
    if path is None:
        if not DEFAULT_CONFIG_PATH.is_file():
            return Config()
        path = DEFAULT_CONFIG_PATH
    path = Path(path)
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except OSError as e:
        raise ConfigError(f"could not read config file {path}: {e}") from e
    except tomllib.TOMLDecodeError as e:
        raise ConfigError(f"{path}: {e}") from e
    try:
        return config_from_dict(data, base_dir=path.resolve().parent)
    except ConfigError as e:
        raise ConfigError(f"{path}: {e}") from e


def config_from_dict(data: Mapping[str, Any],
                     base_dir: Path = REPO_ROOT) -> Config:
    """Build a config from parsed TOML; `base_dir` anchors relative paths."""
    style = data.get("style")
    if isinstance(style, Mapping) and isinstance(style.get("mplstyle"), str):
        mplstyle = Path(style["mplstyle"])
        if not mplstyle.is_absolute():
            mplstyle = (base_dir / mplstyle).resolve()
        data = {**data, "style": {**style, "mplstyle": str(mplstyle)}}
    return _build(data, base=Config())


def _build(data: Mapping[str, Any], *, base: Config) -> Config:
    unknown = sorted(set(data) - set(SECTIONS))
    if unknown:
        raise ConfigError(f"unknown section(s): {', '.join(unknown)}")
    sections: dict[str, Any] = {}
    for name in SECTIONS:
        values = data.get(name, {})
        if not isinstance(values, Mapping):
            raise ConfigError(f"[{name}] must be a table")
        sections[name] = _merge(getattr(base, name), values, name)
    config = Config(**sections)
    config.validate()
    return config


def _merge(section: Any, values: Mapping[str, Any], name: str) -> Any:
    known = {f.name for f in fields(section)}
    unknown = sorted(set(values) - known)
    if unknown:
        raise ConfigError(f"[{name}] unknown key(s): {', '.join(unknown)}")
    changes = {
        key: _coerce(getattr(section, key), value, f"{name}.{key}")
        for key, value in values.items()
    }
    return replace(section, **changes)


def _coerce(default: Any, value: Any, key: str) -> Any:
    """Check `value` has the same type as `default` (ints count as floats)."""
    if isinstance(default, bool):
        if isinstance(value, bool):
            return value
        kind = "true or false"
    elif isinstance(default, int):
        if isinstance(value, int) and not isinstance(value, bool):
            return value
        kind = "an integer"
    elif isinstance(default, float):
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            return float(value)
        kind = "a number"
    elif isinstance(default, str):
        if isinstance(value, str):
            return value
        kind = "a string"
    elif isinstance(default, tuple):
        if isinstance(value, (list, tuple)):
            return tuple(_coerce(default[0], v, f"{key}[{i}]")
                         for i, v in enumerate(value))
        kind = "a list"
    else:  # pragma: no cover - every default is one of the above
        raise TypeError(f"unsupported config type for {key}")
    raise ConfigError(f"{key}: expected {kind}, got {value!r}")


def _problems(c: Config):
    if c.output.format not in OUTPUT_FORMATS:
        yield f"output.format must be one of {', '.join(OUTPUT_FORMATS)}"

    lay = c.layout
    if lay.width <= 0 or lay.height <= 0:
        yield "layout.width and layout.height must be positive"
    if lay.x_padding < 1 or lay.y_padding < 1:
        yield "layout padding must be at least 1 (1 means no padding)"
    if lay.major_ticks < 1:
        yield "layout.major_ticks must be at least 1"
    if lay.line_width <= 0:
        yield "layout.line_width must be positive"

    ins = c.inset
    if ins.max_temperature <= 0:
        yield "inset.max_temperature must be positive"
    if len(ins.bounds) != 4:
        yield "inset.bounds must be [x0, y0, width, height]"
    else:
        x0, y0, w, h = ins.bounds
        if not (w > 0 and h > 0 and x0 >= 0 and y0 >= 0
                and x0 + w <= 1 and y0 + h <= 1):
            yield "inset.bounds must lie inside the axes (fractions 0 to 1)"
        elif not 0 <= ins.margin < 1 - (y0 + h):
            yield "inset.margin must be at least 0 and leave room above the inset"
    if ins.x_ticks < 1 or ins.y_ticks < 1:
        yield "inset.x_ticks and inset.y_ticks must be at least 1"
    if ins.label_size <= 0:
        yield "inset.label_size must be positive"

    leg = c.legend
    for key in ("heat_capacity", "deviations", "transition", "tga"):
        if getattr(leg, key) not in LEGEND_LOCATIONS:
            yield f"legend.{key} must be one of: {', '.join(LEGEND_LOCATIONS)}"
    if not 0 <= leg.offset <= 0.5:
        yield "legend.offset must be between 0 and 0.5"
    if leg.font_size <= 0:
        yield "legend.font_size must be positive"

    sty = c.style
    if not sty.markers:
        yield "style.markers must not be empty"
    for m in sty.markers:
        try:
            MarkerStyle(m)
        except ValueError:
            yield f"style.markers: '{m}' is not a matplotlib marker"
    if not sty.colors:
        yield "style.colors must not be empty"
    for color in (*sty.colors, sty.curve_color):
        if not is_color_like(color) or not color:
            yield f"style: '{color}' is not a colour"
    if not c.style_path.is_file():
        yield f"style.mplstyle: file not found: {c.style_path}"

    for f in fields(c.columns):
        if not getattr(c.columns, f.name).strip():
            yield f"columns.{f.name} must not be empty"
