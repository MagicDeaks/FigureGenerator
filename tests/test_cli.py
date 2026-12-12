"""Command-line options and full runs."""

import numpy as np
import pandas as pd
import pytest
from PIL import Image

from conftest import COLS, heat_capacity_frame
from figure_generator.cli import main, resolve_config
from figure_generator.config import Config

# Options ----------------------------------------------------------------------


def cfg_for(*argv: str) -> Config:
    return resolve_config(["-i", "x.xlsx", *argv])[1]


def test_no_options_gives_config_file_values():
    assert cfg_for() == Config()


@pytest.mark.parametrize(
    ("argv", "expected"),
    [
        (["--tga"], True),
        (["--no-tga"], False),
        (["-g"], True),
        (["-g", "yes"], True),
        (["-g", "false"], False),
        (["-g", "0"], False),
    ],
)
def test_boolean_flags(argv, expected):
    assert cfg_for(*argv).figures.tga is expected


def test_old_style_short_flags_still_work():
    cfg = cfg_for("-d", "false", "-m", "f", "-k", "t")
    assert not cfg.figures.dev_split
    assert not cfg.inset.deviations
    assert cfg.figures.transition


def test_value_options_map_to_config():
    cfg = cfg_for("-o", "out", "-f", "pdf", "-x", "1.2", "-y", "1.3", "-t", "10",
                  "--fig-width", "3", "--fig-height", "2")
    assert cfg.output.directory == "out" and cfg.output.format == "pdf"
    assert (cfg.layout.x_padding, cfg.layout.y_padding) == (1.2, 1.3)
    assert cfg.inset.max_temperature == 10.0
    assert cfg.figsize == (3.0, 2.0)


@pytest.mark.parametrize(
    "argv",
    [
        ["-g", "maybe"],  # the original lambda silently read this as False
        ["-x", "0.9"],
        ["-t", "0"],
        ["--fig-width", "0"],
        ["-f", "gif"],
    ],
)
def test_invalid_options_exit(argv):
    with pytest.raises(SystemExit):
        cfg_for(*argv)


def test_config_file_is_used_and_options_override_it(tmp_path):
    path = tmp_path / "mine.toml"
    path.write_text('[output]\nformat = "pdf"\n[layout]\nwidth = 3.25\n'
                    "[figures]\ntga = true\n", encoding="utf-8")
    cfg = cfg_for("-c", str(path), "-f", "png")
    assert cfg.output.format == "png"  # option wins
    assert cfg.layout.width == 3.25  # from the file
    assert cfg.figures.tga  # from the file


def test_invalid_config_file_exits_with_message(tmp_path, capsys):
    path = tmp_path / "bad.toml"
    path.write_text("[layout]\nwidht = 4\n", encoding="utf-8")
    with pytest.raises(SystemExit):
        cfg_for("-c", str(path))
    assert "unknown key(s): widht" in capsys.readouterr().err


# Full runs --------------------------------------------------------------------


def write_workbook(path, sheets):
    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        for name, df in sheets.items():
            df.to_excel(writer, sheet_name=name, index=False)


@pytest.fixture
def workbook(tmp_path):
    transition = heat_capacity_frame()
    spline_t = np.linspace(4.0, 12.0, 30)
    transition[COLS.transition_temperature] = pd.Series(np.linspace(4.0, 12.0, 15))
    transition[COLS.transition_heat_capacity] = pd.Series(
        np.sin(np.linspace(0, 3, 15)) + 1)
    transition[COLS.spline_temperature] = pd.Series(spline_t)
    transition[COLS.spline_heat_capacity] = pd.Series(np.sin(spline_t / 4.0) + 1)

    sheets = {f"S{i}": heat_capacity_frame() for i in range(7)}
    sheets["Gd_2O_3⋅0.96H_2O HP"] = transition
    sheets["no deviations"] = heat_capacity_frame().drop(
        columns=[COLS.fit_deviations])
    sheets["TGA only"] = pd.DataFrame({
        COLS.tga_temperature: np.linspace(25.0, 800.0, 50),
        COLS.tga_mass: np.linspace(100.0, 60.0, 50),
    })
    path = tmp_path / "data.xlsx"
    write_workbook(path, sheets)
    return path


def test_full_run_from_another_directory(workbook, tmp_path, monkeypatch):
    # Style and config files are found relative to the code, not the cwd.
    monkeypatch.chdir(tmp_path)
    out = tmp_path / "out" / "nested"
    code = main(["-i", str(workbook), "-o", str(out), "-f", "png",
                 "--tga", "--transition"])
    assert code == 0
    assert {p.name for p in out.iterdir()} == {
        "heat_capacity.png",
        *(f"deviations_S{i}.png" for i in range(7)),
        "deviations_Gd_2O_3_0.96H_2O_HP.png",
        "transition_Gd_2O_3_0.96H_2O_HP.png",
        "tga_TGA_only.png",
    }


def test_saved_figure_has_exact_size(workbook, tmp_path):
    out = tmp_path / "out"
    main(["-i", str(workbook), "-o", str(out), "-f", "png",
          "--fig-width", "3.25", "--fig-height", "2.5", "--no-deviations"])
    with Image.open(out / "heat_capacity.png") as img:
        assert img.size == (round(3.25 * 600), round(2.5 * 600))


def test_combined_deviations(workbook, tmp_path):
    out = tmp_path / "out"
    main(["-i", str(workbook), "-o", str(out), "--no-dev-split",
          "--no-heat-capacity"])
    assert {p.name for p in out.iterdir()} == {"deviations.svg"}


def test_output_settings_from_config_file(workbook, tmp_path):
    out = tmp_path / "from_config"
    path = tmp_path / "run.toml"
    path.write_text(f"[output]\ndirectory = '{out.as_posix()}'\nformat = 'pdf'\n"
                    "[figures]\ndeviations = false\n", encoding="utf-8")
    assert main(["-i", str(workbook), "-c", str(path)]) == 0
    assert {p.name for p in out.iterdir()} == {"heat_capacity.pdf"}


def test_missing_input_file_fails_cleanly(tmp_path, caplog):
    out = tmp_path / "out"
    assert main(["-i", str(tmp_path / "nope.xlsx"), "-o", str(out)]) == 1
    assert "Could not read" in caplog.text
    assert not out.exists()


def test_non_excel_input_fails_cleanly(tmp_path):
    bad = tmp_path / "bad.xlsx"
    bad.write_text("not a workbook")
    assert main(["-i", str(bad), "-o", str(tmp_path / "out")]) == 1
    assert not (tmp_path / "out").exists()
