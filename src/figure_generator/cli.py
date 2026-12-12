"""Command-line interface.

Settings come from the config file (`config.toml` at the repo root by
default, or `--config`); any option given on the command line overrides it.
"""

from __future__ import annotations

import argparse
import logging
import sys
import zipfile
from collections.abc import Sequence
from typing import Any

from openpyxl.utils.exceptions import InvalidFileException

from figure_generator.config import (
    DEFAULT_CONFIG_PATH,
    OUTPUT_FORMATS,
    Config,
    ConfigError,
    load_config,
)
from figure_generator.data import load_samples
from figure_generator.pipeline import generate_figures

log = logging.getLogger("figure_generator")

# Command-line destination -> config key it overrides.
OVERRIDES = {
    "output_dir": "output.directory",
    "format": "output.format",
    "x_padding": "layout.x_padding",
    "y_padding": "layout.y_padding",
    "inset_temp": "inset.max_temperature",
    "fig_width": "layout.width",
    "fig_height": "layout.height",
    "heat_capacity": "figures.heat_capacity",
    "deviations": "figures.deviations",
    "dev_split": "figures.dev_split",
    "make_inset": "inset.deviations",
    "tga": "figures.tga",
    "transition": "figures.transition",
}


def str_to_bool(value: str) -> bool:
    lowered = value.strip().lower()
    if lowered in {"true", "1", "t", "y", "yes"}:
        return True
    if lowered in {"false", "0", "f", "n", "no"}:
        return False
    raise argparse.ArgumentTypeError(f"expected true or false, got '{value}'")


def add_bool_flag(parser: argparse.ArgumentParser, short: str | None,
                  long: str, help: str) -> None:
    """Add --name/--no-name, plus a short form that takes an optional value.

    The short form keeps older invocations like `-d false` working; `-d` on
    its own means true. Left out, the config file decides.
    """
    dest = long.lstrip("-").replace("-", "_")
    parser.add_argument(long, dest=dest, action=argparse.BooleanOptionalAction,
                        default=argparse.SUPPRESS, help=help)
    if short:
        parser.add_argument(short, dest=dest, type=str_to_bool, nargs="?",
                            const=True, default=argparse.SUPPRESS,
                            metavar="BOOL",
                            help=f"Same as {long}/--no-{long.lstrip('-')}.")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Automated pipeline to process Excel data into "
        "publication-ready figures. Options left out take their value from "
        "the config file.",
        argument_default=argparse.SUPPRESS,
    )
    parser.add_argument("-i", "--input", required=True,
                        help="Path to input Excel file.")
    parser.add_argument("-c", "--config", default=None,
                        help=f"Config file (default: {DEFAULT_CONFIG_PATH.name}"
                        " at the repo root, if present).")
    parser.add_argument("-o", "--output-dir", help="Output directory.")
    parser.add_argument("-f", "--format", choices=OUTPUT_FORMATS,
                        help="Output file format.")
    parser.add_argument("-x", "--x-padding", type=float,
                        help="Padding for x-axes. 1 means no padding.")
    parser.add_argument("-y", "--y-padding", type=float,
                        help="Padding for y-axes. 1 means no padding.")
    parser.add_argument("-t", "--inset-temp", type=float,
                        help="Maximum temperature of the insets.")
    parser.add_argument("--fig-width", type=float,
                        help="Figure width in inches.")
    parser.add_argument("--fig-height", type=float,
                        help="Figure height in inches.")
    add_bool_flag(parser, None, "--heat-capacity",
                  "Generate the heat-capacity figure.")
    add_bool_flag(parser, None, "--deviations", "Generate deviation figures.")
    add_bool_flag(parser, "-d", "--dev-split",
                  "One deviation figure per sample instead of a combined one.")
    add_bool_flag(parser, "-m", "--make-inset",
                  "Add a low-temperature inset to deviation figures.")
    add_bool_flag(parser, "-g", "--tga", "Generate TGA figures.")
    add_bool_flag(parser, "-k", "--transition",
                  "Generate transition figures.")
    return parser


def overrides_from_args(args: argparse.Namespace) -> dict[str, Any]:
    given = vars(args)
    return {key: given[dest] for dest, key in OVERRIDES.items() if dest in given}


def resolve_config(argv: Sequence[str] | None = None
                   ) -> tuple[argparse.Namespace, Config]:
    """Parse arguments and build the final configuration.

    Exits with a usage error if the config file or an option is invalid.
    """
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        cfg = load_config(args.config).override(overrides_from_args(args))
    except ConfigError as e:
        parser.error(str(e))
    return args, cfg


def setup_logging() -> None:
    # Configure only this package's logger, so matplotlib's own INFO messages
    # (font substitutions and the like) stay hidden.
    if not log.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(message)s"))
        log.addHandler(handler)
    log.setLevel(logging.INFO)


def main(argv: Sequence[str] | None = None) -> int:
    # Sheet names often contain characters (e.g. "⋅") that a Windows console
    # can't encode; replace them rather than crash.
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(errors="backslashreplace")

    args, cfg = resolve_config(argv)
    setup_logging()
    log.info("Loading data from: %s", args.input)
    log.info("Output directory: %s", cfg.output.directory)

    try:
        samples = load_samples(args.input)
    except (OSError, ValueError, InvalidFileException,
            zipfile.BadZipFile) as e:
        log.error("Could not read %s: %s", args.input, e)
        return 1

    generate_figures(samples, cfg)
    return 0
