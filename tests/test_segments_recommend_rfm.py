from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from bda import recommend, rfm, segments, stability


def _df(baskets: list[list[str]], start: str = "2011-01-01", country: str = "UK") -> pd.DataFrame:
    rows = []
    for k, b in enumerate(baskets):
        for it in b:
            rows.append({"InvoiceNo": f"{start}-{k}", "StockCode": it, "Description": it.upper(), "Quantity": 1, "UnitPrice": 1.0, "CustomerID": float(k % 3), "Country": country, "InvoiceDate": pd.Timestamp(start) + pd.Timedelta(days=k)})
    return pd.DataFrame(rows)


def test_jaccard() -> None:
    assert segments.jaccard({1, 2}, {2, 3}) == pytest.approx(1 / 3)
    assert segments.jaccard(set(), set()) == 1.0


def test_mine_and_compare() -> None:
    a = segments.mine_segment(_df([["x", "y"]] * 8 + [["z"]] * 2), "A", 0.3, 0.5)
    b = segments.mine_segment(_df([["x", "z"]] * 8 + [["y"]] * 2), "B", 0.3, 0.5)
    assert (("x",), ("y",)) in a.keys and (("x",), ("z",)) in b.keys
    c = segments.compare_pair(a, b)
    assert c["common"] == 0 and c["jaccard"] == 0.0


def test_rule_counts_in() -> None:
    df = _df([["a", "b"], ["a"], ["b", "c"], ["a", "b", "c"]])
    ct = segments.rule_counts_in(df, [(("a",), ("b",)), (("a", "b"), ("c",))])
    assert ct.loc[0, ["n_ab", "n_a", "n_b", "n"]].tolist() == [2, 3, 3, 4]
    assert ct.loc[1, ["n_ab", "n_a", "n_b"]].tolist() == [1, 2, 2]


def test_unique_rules_test_direction() -> None:
    a = segments.mine_segment(_df([["x", "y"]] * 30 + [["q"]] * 10), "A", 0.2, 0.5)
    other = _df([["x"]] * 20 + [["y"]] * 20)
    u = segments.unique_rules_with_test(a, other)
    assert (u["support_other"] == 0).all()
    assert (u["p_bh"] < 0.05).all()


def test_holdout_validation() -> None:
    train = _df([["a", "b"]] * 10 + [["c"]] * 2, start="2011-01-01")
    test = _df([["a"]] * 10 + [["a", "b"]] * 2, start="2011-10-01")
    val, summ = stability.holdout_validation(train, test, 0.2, 0.5)
    assert summ["train_rules"] == 2
    row = val[(val["antecedent_codes"] == ("a",)) & (val["consequent_codes"] == ("b",))].iloc[0]
    assert row["confidence_test"] == pytest.approx(2 / 12)
    assert not row["confidence_holds"]


def test_split_by_date() -> None:
    df = _df([["a"]] * 5, start="2011-08-29")
    tr, te = stability.split_by_date(df, "2011-09-01")
    assert len(tr) == 3 and len(te) == 2


def test_rule_recommender_and_popularity() -> None:
    rules = pd.DataFrame(
        {
            "antecedent_codes": [("a",), ("a", "b"), ("c",)],
            "consequent_codes": [("x",), ("y",), ("a",)],
            "confidence": [0.6, 0.9, 0.7],
        }
    )
    m = recommend.RuleRecommender(rules, "confidence", popularity=["p", "x", "q"], backfill=True)
    assert m.recommend(frozenset({"a", "b"}), 3) == ["y", "x", "p"]
    assert m.recommend(frozenset({"a"}), 1) == ["x"]
    assert recommend.RuleRecommender(rules, "confidence").recommend(frozenset({"z"}), 3) == []
    pop = recommend.PopularityRecommender(["a", "b", "c"])
    assert pop.recommend(frozenset({"a"}), 2) == ["b", "c"]


def test_cooccurrence_recommender() -> None:
    baskets = [frozenset({"a", "b"})] * 5 + [frozenset({"a", "c"})] * 3
    m = recommend.CooccurrenceRecommender(baskets)
    assert m.recommend(frozenset({"a"}), 2) == ["b", "c"]


def test_loo_and_evaluate() -> None:
    baskets = [frozenset({"a", "b"}), frozenset({"a"}), frozenset({"a", "b", "c"})]
    cases = recommend.loo_cases(baskets, seed=1)
    assert len(cases) == 2
    for rest, hidden in cases:
        assert hidden not in rest
    pop = recommend.PopularityRecommender(["a", "b", "c"])
    met, hits = recommend.evaluate(pop, cases, ks=(1, 3))
    assert hits.shape == (2, 2)
    assert met["hit@3"] == 1.0
    assert met["precision@3"] == pytest.approx(1 / 3)


def test_mcnemar_and_bootstrap() -> None:
    a = np.array([True] * 30 + [False] * 70)
    b = np.array([False] * 100)
    a_only, b_only, p = recommend.mcnemar(a, b)
    assert (a_only, b_only) == (30, 0) and p < 1e-6
    lo, hi = recommend.bootstrap_ci(a.astype(float), n_boot=500)
    assert lo < 0.3 < hi


def test_rfm() -> None:
    df = _df([["a"], ["b"], ["a", "b"], ["c"], ["a"], ["b"]] * 5)
    t = rfm.rfm_table(df)
    assert set(t.columns) == {"recency_days", "frequency", "monetary"}
    assert t["frequency"].sum() == df["InvoiceNo"].nunique()
    s = rfm.quintile_score(pd.Series(range(10)))
    assert s.min() == 1 and s.max() == 5 and s.value_counts().eq(2).all()
    assert rfm.quintile_score(pd.Series(range(10)), higher_is_better=False).iloc[0] == 5
    assert rfm.name_segment(5, 5, 5) == "Champions"
    assert rfm.name_segment(1, 5, 5) == "At risk"
    assert rfm.name_segment(1, 1, 1) == "Hibernating"
    assert rfm.name_segment(5, 1, 1) == "Potential"
