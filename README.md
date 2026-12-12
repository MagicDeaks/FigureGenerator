# FigureGenerator

Turns heat-capacity measurements in an Excel workbook into publication-ready
figures: a heat-capacity plot with a low-temperature inset, fit-deviation
plots, and optionally transition and TGA plots.

## Setup

```powershell
python -m pip install -r requirements.txt
```

The style uses Arial for text and math. Where Arial isn't installed (common
on Linux), matplotlib falls back to Helvetica or DejaVu Sans and warns.

## Usage

```powershell
python src/main.py -i "path/to/data.xlsx" -o figures
```

Run `python src/main.py --help` for every option. The main ones:

| Option | Default | Effect |
|---|---|---|
| `-o`, `--output-dir` | `./figures` | Where figures are written (created if missing). |
| `-f`, `--format` | `svg` | `svg`, `pdf`, `png` or `jpg`. |
| `-x`, `--x-padding` / `-y`, `--y-padding` | `1.05` / `1.1` | Axis padding; `1` means none. |
| `-t`, `--inset-temp` | `14.8` | Upper temperature (K) of the insets. |
| `--fig-width`, `--fig-height` | `5`, `3.5` | Exact figure size in inches. |
| `--no-heat-capacity`, `--no-deviations` | | Skip those figures. |
| `--no-dev-split` (or `-d false`) | split | One combined deviation figure instead of one per sample. |
| `--no-make-inset` (or `-m false`) | inset | No inset on deviation figures. |
| `--tga` (or `-g`) | off | TGA figures. |
| `--transition` (or `-k`) | off | Transition figures. |

Output files are named after the sheet, e.g. `deviations_SmOHCO_3.svg`.

## Workbook layout

One sample per sheet. The sheet name is the legend label and is rendered as
mathtext, so `Gd_2O_3` shows subscripts. Columns are matched by header name and
can be in any order and of different lengths; blank and non-numeric cells are
ignored.

| Figure | Columns |
|---|---|
| Heat capacity | `Measured Temperature`, `Measured Heat Capacity`; optional `Smoothed Temperature`, `Smoothed Heat Capacity` |
| Deviations | `Measured Temperature`, `Fit Deviations` (percent) |
| Transition | `Transition Temperature`, `Transition Heat Capacity`, `Spline Temperature`, `Spline Heat Capacity` |
| TGA | `TGA Temperature` (°C), `TGA Mass Loss` (%) |

A sheet missing a figure's columns is skipped for that figure, with a message.

## Tests

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest
```
