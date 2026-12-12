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

Settings come from [`config.toml`](config.toml) (see [Configuration](#configuration)).
Command-line options override it for one run. Run `python src/main.py --help`
for every option. The main ones:

| Option | Default | Effect |
|---|---|---|
| `-c`, `--config` | `config.toml` | Use another config file. |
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

The defaults shown are those in `config.toml`. Output files are named after
the sheet, e.g. `deviations_SmOHCO_3.svg`.

## Configuration

`config.toml` at the repo root is loaded automatically. It lists every setting
with its default value and a comment, grouped into sections:

| Section | Controls |
|---|---|
| `[output]` | Output directory and file format. |
| `[figures]` | Which figures to make, and split or combined deviations. |
| `[layout]` | Figure size, axis padding, tick count, line width. |
| `[inset]` | Inset on/off per figure, maximum temperature, position and size, ticks. |
| `[legend]` | Legend position per figure, distance from the edges, font size, frame. |
| `[style]` | Matplotlib style file, sample markers and colours, curve colour. |
| `[labels]` | Axis labels (mathtext). |
| `[columns]` | Column headers to read from each sheet. |

To keep several setups, copy the file, change what you need (any key you leave
out keeps its default) and pass it with `--config`. Unknown keys, wrong types
and out-of-range values are reported with the offending key. Fonts, tick
directions and other matplotlib settings live in `style.mplstyle`.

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

Header names can be changed in the `[columns]` section of the config. A sheet
missing a figure's columns is skipped for that figure, with a message.

## Code layout

| File | Contents |
|---|---|
| `src/main.py` | Entry point. |
| `src/figure_generator/cli.py` | Command-line options and `main`. |
| `src/figure_generator/config.py` | Settings, defaults, loading and validation. |
| `src/figure_generator/data.py` | Reading the workbook; clean columns per sheet. |
| `src/figure_generator/labels.py` | Legend labels and file names from sheet names. |
| `src/figure_generator/limits.py` | Axis-limit arithmetic. |
| `src/figure_generator/axes.py` | Shared plotting and axis formatting. |
| `src/figure_generator/figures.py` | The four figure types. |
| `src/figure_generator/pipeline.py` | Builds and saves every enabled figure. |

## Tests

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest
```
