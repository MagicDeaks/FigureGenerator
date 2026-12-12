import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402

from figure_generator.config import Config  # noqa: E402
from figure_generator.data import Sample  # noqa: E402
from figure_generator.labels import slugify  # noqa: E402

COLS = Config().columns


def heat_capacity_frame(t_min: float = 2.0, t_max: float = 300.0,
                        n: int = 60, deviation_scale: float = 1.0) -> pd.DataFrame:
    """A sheet with the default column names."""
    t = np.linspace(t_min, t_max, n)
    cp = 0.0005 * t**2 + 0.1 * t
    return pd.DataFrame({
        COLS.measured_temperature: t,
        COLS.measured_heat_capacity: cp,
        COLS.fit_deviations: deviation_scale * np.sin(t / 20.0),
        COLS.smoothed_temperature: t,
        COLS.smoothed_heat_capacity: cp,
    })


def sample(index: int, df: pd.DataFrame, name: str | None = None) -> Sample:
    name = name or f"Sample {index}"
    return Sample(index, name, slugify(name), df)


@pytest.fixture(autouse=True)
def close_figures():
    yield
    plt.close("all")


@pytest.fixture
def cfg() -> Config:
    return Config()


@pytest.fixture
def style(cfg):
    with plt.style.context(cfg.style_path):
        yield
