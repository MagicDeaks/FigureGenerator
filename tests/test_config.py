"""Loading, validating and overriding the configuration."""

from dataclasses import replace

import pytest
from matplotlib.colors import is_color_like

from figure_generator.axes import legend_anchor
from figure_generator.config import (
    DEFAULT_CONFIG_PATH,
    DEFAULT_STYLE_PATH,
    Config,
    ConfigError,
    config_from_dict,
    load_config,
)
from figure_generator.labels import is_valid_mathtext


def write(tmp_path, text: str):
    path = tmp_path / "config.toml"
    path.write_text(text, encoding="utf-8")
    return path


def test_shipped_config_matches_built_in_defaults():
    # config.toml documents the defaults; keep the two in step.
    assert load_config(DEFAULT_CONFIG_PATH) == Config()


def test_defaults_are_valid():
    Config().validate()


def test_no_path_uses_repo_config_or_defaults():
    assert load_config() == Config()


def test_partial_file_keeps_other_defaults(tmp_path):
    cfg = load_config(write(tmp_path, """
        [layout]
        width = 3.25
        [legend]
        deviations = "lower left"
    """))
    assert cfg.layout.width == 3.25
    assert cfg.legend.deviations == "lower left"
    assert cfg.layout.height == Config().layout.height
    assert cfg.style == replace(Config().style)


def test_integers_are_accepted_for_floats(tmp_path):
    cfg = load_config(write(tmp_path, "[layout]\nwidth = 4\n"))
    assert cfg.layout.width == 4.0 and isinstance(cfg.layout.width, float)


def test_style_path_is_relative_to_the_config_file(tmp_path):
    (tmp_path / "mine.mplstyle").write_text("font.size: 9\n")
    cfg = load_config(write(tmp_path, '[style]\nmplstyle = "mine.mplstyle"\n'))
    assert cfg.style_path == (tmp_path / "mine.mplstyle").resolve()


def test_file_elsewhere_still_finds_the_default_style(tmp_path):
    cfg = load_config(write(tmp_path, "[layout]\nwidth = 4\n"))
    assert cfg.style_path == DEFAULT_STYLE_PATH


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("[nope]\na = 1\n", "unknown section"),
        ("[layout]\nwidht = 4\n", "unknown key(s): widht"),
        ('[layout]\nwidth = "wide"\n', "layout.width: expected a number"),
        ("[figures]\ntga = 1\n", "figures.tga: expected true or false"),
        ("[layout]\nmajor_ticks = 7.5\n", "expected an integer"),
        ("[style]\ncolors = [1, 2]\n", "style.colors[0]: expected a string"),
        ("[layout]\nx_padding = 0.9\n", "padding must be at least 1"),
        ('[output]\nformat = "gif"\n', "output.format must be one of"),
        ("[style]\ncolors = []\n", "style.colors must not be empty"),
        ('[style]\ncolors = ["notacolour"]\n', "is not a colour"),
        ('[style]\nmarkers = ["Q"]\n', "is not a matplotlib marker"),
        ('[style]\nmplstyle = "missing.mplstyle"\n', "file not found"),
        ("[inset]\nbounds = [0.5, 0.1, 0.4]\n", "inset.bounds must be"),
        ("[inset]\nbounds = [0.8, 0.1, 0.4, 0.4]\n", "inside the axes"),
        ("[inset]\nmargin = 0.6\n", "inset.margin"),
        ('[legend]\ntga = "top"\n', "legend.tga must be one of"),
        ('[columns]\nfit_deviations = " "\n', "columns.fit_deviations"),
        ("[layout\n", "Expected"),  # TOML syntax error
    ],
)
def test_invalid_files_are_reported(tmp_path, text, message):
    with pytest.raises(ConfigError) as excinfo:
        load_config(write(tmp_path, text))
    assert message in str(excinfo.value)


def test_missing_file_is_reported(tmp_path):
    with pytest.raises(ConfigError, match="could not read"):
        load_config(tmp_path / "absent.toml")


def test_override_applies_and_validates():
    cfg = Config().override({"layout.x_padding": 1.2, "figures.tga": True})
    assert cfg.layout.x_padding == 1.2 and cfg.figures.tga
    with pytest.raises(ConfigError):
        Config().override({"layout.x_padding": 0.5})


def test_config_from_dict_rejects_non_table_section():
    with pytest.raises(ConfigError, match=r"\[layout\] must be a table"):
        config_from_dict({"layout": 5})


def test_default_styles_are_valid():
    style = Config().style
    assert all(is_color_like(c) for c in style.colors)
    # The first nine samples all look different, and styles cycle after that.
    looks = {(style.marker_for(i), style.color_for(i)) for i in range(9)}
    assert len(looks) == 9
    assert style.color_for(len(style.colors)) == style.colors[0]


@pytest.mark.parametrize("label", list(vars(Config().labels).values()))
def test_default_axis_labels_parse(label):
    assert is_valid_mathtext(label)


@pytest.mark.parametrize(
    ("loc", "anchor"),
    [
        ("upper left", (0.05, 0.95)),
        ("upper right", (0.95, 0.95)),
        ("lower center", (0.5, 0.05)),
        ("center right", (0.95, 0.5)),
        ("center", (0.5, 0.5)),
        ("best", None),
    ],
)
def test_legend_anchor(loc, anchor):
    assert legend_anchor(loc, 0.05) == anchor
