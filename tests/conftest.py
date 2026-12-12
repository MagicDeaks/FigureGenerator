import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402

import main  # noqa: E402


def heat_capacity_frame(t_min: float = 2.0, t_max: float = 300.0,
                        n: int = 60, deviation_scale: float = 1.0) -> pd.DataFrame:
    t = np.linspace(t_min, t_max, n)
    cp = 0.0005 * t**2 + 0.1 * t
    return pd.DataFrame({
        main.MEASURED_T: t,
        main.MEASURED_CP: cp,
        main.FIT_DEVIATIONS: deviation_scale * np.sin(t / 20.0),
        main.SMOOTHED_T: t,
        main.SMOOTHED_CP: cp,
    })


def sample(index: int, df: pd.DataFrame, name: str | None = None) -> main.Sample:
    name = name or f"Sample {index}"
    return main.Sample(index, name, main.slugify(name), df)


@pytest.fixture(autouse=True)
def close_figures():
    yield
    plt.close("all")


@pytest.fixture
def style():
    with plt.style.context(main.STYLE_PATH):
        yield
