from __future__ import annotations

import numpy as np
import pandas as pd

from bda import cleaning, eda, quality


def test_gini_bounds() -> None:
    assert eda.gini(np.ones(10)) == 0.0
    g = eda.gini(np.array([0] * 99 + [1]))
    assert 0.98 < g <= 1.0
    assert eda.gini(np.array([])) == 0.0


def test_basket_sizes_and_support(toy_raw: pd.DataFrame) -> None:
    out, _ = cleaning.clean(toy_raw)
    bs = eda.basket_sizes(out)
    assert bs.to_dict() == {"1": 2, "2": 1, "8": 2}
    sup = eda.item_support(out)
    assert sup["A"] == 1.0
    assert abs(sup["Y"] - 1 / 3) < 1e-12


def test_quality_helpers() -> None:
    df = pd.DataFrame(
        {
            "StockCode": ["1a", "1A", "2", "2", "3"],
            "Description": ["x", "x", "y", "y2", "x"],
            "UnitPrice": [1.0, 1.0, 1.0, 20.0, 2.0],
        }
    )
    assert set(quality.case_collisions(df)["StockCode"]) == {"1a", "1A"}
    assert list(quality.description_variants(df).index) == ["2"]
    assert quality.code_variants(df).loc["x", "n_codes"] == 3
    assert quality.price_dispersion(df).loc["2", "max_over_min"] == 20.0


def test_iqr_outliers() -> None:
    s = pd.Series([1.0] * 50 + [2.0] * 50 + [1000.0])
    assert quality.iqr_outliers(s).sum() == 1


def test_monthly_partial_flag(toy_raw: pd.DataFrame) -> None:
    out, _ = cleaning.clean(toy_raw)
    mt = eda.monthly_table(out)
    assert mt["partial_month"].iloc[-1]
