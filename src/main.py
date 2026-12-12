"""Run the figure generator: `python src/main.py -i data.xlsx`.

The code lives in the `figure_generator` package next to this file.
"""

import sys

from figure_generator.cli import main

if __name__ == "__main__":
    sys.exit(main())
