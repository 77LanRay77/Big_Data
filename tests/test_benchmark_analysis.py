from __future__ import annotations

import pandas as pd
import pytest

from bda import benchmark, perf_analysis


def _bench() -> pd.DataFrame:
    rows = []
    for ms, times in ((0.05, {"apriori": 1.0, "eclat": 0.5, "fpgrowth": 2.0}), (0.01, {"apriori": 4.0, "eclat": 2.0, "fpgrowth": 3.0})):
        for a, t in times.items():
            rows.append({"algorithm": a, "min_sup": ms, "status": "ok", "time_mean": t, "n_itemsets": 10 if ms == 0.05 else 100, "rss_delta_mb_mean": 1.0})
    rows.append({"algorithm": "mlxtend_apriori", "min_sup": 0.01, "status": "timeout"})
    return pd.DataFrame(rows)


def test_fastest_and_ratio() -> None:
    f = perf_analysis.fastest_table(_bench())
    assert f.loc[0.05, "fastest"] == "eclat"
    assert f.loc[0.05, "speedup_vs_2nd"] == pytest.approx(2.0)
    assert "mlxtend_apriori:timeout" in f.loc[0.01, "not_ok"]
    r = perf_analysis.ratio_table(_bench())
    assert r.loc[0.01, "apriori"] == pytest.approx(2.0)


def test_consistency_and_cost() -> None:
    c = perf_analysis.consistency(_bench())
    assert c["consistent"].all()
    cost = perf_analysis.per_itemset_cost(_bench())
    assert cost[("us_per_itemset", "eclat")].loc[0.05] == pytest.approx(0.5 / 10 * 1e6)


def test_sample_is_deterministic() -> None:
    b = [[i] for i in range(100)]
    s1 = benchmark.sample(b, 0.3, 42)
    assert len(s1) == 30 and s1 == benchmark.sample(b, 0.3, 42)
    assert benchmark.sample(b, 1.0, 1) is b


def test_scaling_exponent() -> None:
    df = pd.DataFrame({"algorithm": ["a"] * 4, "min_sup": [0.01] * 4, "status": ["ok"] * 4, "n_transactions": [10, 100, 1000, 10000], "time_mean": [1, 10, 100, 1000]})
    e = benchmark.scaling_exponents(df)
    assert e.loc[0, "loglog_slope"] == pytest.approx(1.0)
