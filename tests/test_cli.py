import numpy as np
import pandas as pd
import pytest
from PIL import Image

import main
from conftest import heat_capacity_frame

# Argument parsing -------------------------------------------------------------


def test_defaults():
    args = main.parse_args(["-i", "data.xlsx"])
    assert args.dev_split and args.make_inset and args.heat_capacity
    assert not args.tga and not args.transition
    assert args.format == "svg"
    assert (args.fig_width, args.fig_height) == main.DEFAULT_FIGSIZE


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
    assert main.parse_args(["-i", "x.xlsx", *argv]).tga is expected


def test_old_style_short_flags_still_work():
    args = main.parse_args(["-i", "x.xlsx", "-d", "false", "-m", "f", "-k", "t"])
    assert not args.dev_split and not args.make_inset and args.transition


@pytest.mark.parametrize(
    "argv",
    [
        ["-g", "maybe"],  # the old lambda silently read this as False
        ["-x", "0.9"],
        ["-t", "0"],
        ["--fig-width", "0"],
        ["-f", "gif"],
    ],
)
def test_invalid_arguments_exit(argv):
    with pytest.raises(SystemExit):
        main.parse_args(["-i", "x.xlsx", *argv])


# End to end -------------------------------------------------------------------


def write_workbook(path, sheets):
    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        for name, df in sheets.items():
            df.to_excel(writer, sheet_name=name, index=False)


@pytest.fixture
def workbook(tmp_path):
    transition = heat_capacity_frame()
    spline_t = np.linspace(4.0, 12.0, 30)
    transition[main.TRANSITION_T] = pd.Series(np.linspace(4.0, 12.0, 15))
    transition[main.TRANSITION_CP] = pd.Series(np.sin(np.linspace(0, 3, 15)) + 1)
    transition[main.SPLINE_T] = pd.Series(spline_t)
    transition[main.SPLINE_CP] = pd.Series(np.sin(spline_t / 4.0) + 1)

    sheets = {f"S{i}": heat_capacity_frame() for i in range(7)}
    sheets["Gd_2O_3⋅0.96H_2O HP"] = transition
    sheets["no deviations"] = heat_capacity_frame().drop(
        columns=[main.FIT_DEVIATIONS])
    sheets["TGA only"] = pd.DataFrame({
        main.TGA_T: np.linspace(25.0, 800.0, 50),
        main.TGA_MASS: np.linspace(100.0, 60.0, 50),
    })
    path = tmp_path / "data.xlsx"
    write_workbook(path, sheets)
    return path


def test_full_run_from_another_directory(workbook, tmp_path, monkeypatch):
    # The style file used to be found relative to the working directory.
    monkeypatch.chdir(tmp_path)
    out = tmp_path / "out" / "nested"
    code = main.main(["-i", str(workbook), "-o", str(out), "-f", "png",
                      "--tga", "--transition"])
    assert code == 0

    names = {p.name for p in out.iterdir()}
    expected = {
        "heat_capacity.png",
        *(f"deviations_S{i}.png" for i in range(7)),
        "deviations_Gd_2O_3_0.96H_2O_HP.png",
        "transition_Gd_2O_3_0.96H_2O_HP.png",
        "tga_TGA_only.png",
    }
    assert names == expected


def test_saved_figure_has_exact_size(workbook, tmp_path):
    out = tmp_path / "out"
    main.main(["-i", str(workbook), "-o", str(out), "-f", "png",
               "--fig-width", "3.25", "--fig-height", "2.5",
               "--no-deviations"])
    with Image.open(out / "heat_capacity.png") as img:
        assert img.size == (round(3.25 * 600), round(2.5 * 600))


def test_combined_deviations(workbook, tmp_path):
    out = tmp_path / "out"
    main.main(["-i", str(workbook), "-o", str(out), "--no-dev-split",
               "--no-heat-capacity"])
    assert {p.name for p in out.iterdir()} == {"deviations.svg"}


def test_missing_input_file_fails_cleanly(tmp_path, caplog):
    code = main.main(["-i", str(tmp_path / "nope.xlsx"), "-o", str(tmp_path)])
    assert code == 1
    assert "Could not read" in caplog.text


def test_non_excel_input_fails_cleanly(tmp_path, caplog):
    bad = tmp_path / "bad.xlsx"
    bad.write_text("not a workbook")
    code = main.main(["-i", str(bad), "-o", str(tmp_path / "out")])
    assert code == 1
    assert not (tmp_path / "out").exists()
