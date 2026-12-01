from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from mlxtend.frequent_patterns import association_rules
from mlxtend.frequent_patterns import fpgrowth as mlx_fpgrowth
from scipy import stats

from bda import measures, transactions
from bda.fim import fpgrowth
from bda.rules import generate, rule_keys


def test_han_milk_coffee_table() -> None:
    """Han, Kamber & Pei Table 6.9, dataset D1: mc=10,000, m¬c=1,000, ¬mc=1,000, ¬m¬c=100,000."""
    mc, m_nc, nm_c, nm_nc = 10_000, 1_000, 1_000, 100_000
    n = mc + m_nc + nm_c + nm_nc
    r = measures.compute(mc, mc + m_nc, mc + nm_c, n).iloc[0]
    assert r["all_confidence"] == pytest.approx(0.91, abs=0.005)
    assert r["max_confidence"] == pytest.approx(0.91, abs=0.005)
    assert r["kulczynski"] == pytest.approx(0.91, abs=0.005)
    assert r["cosine"] == pytest.approx(0.91, abs=0.005)
    assert r["lift"] == pytest.approx(9.26, abs=0.01)
    assert r["chi2"] == pytest.approx(90557, rel=1e-3)
    assert r["imbalance_ratio"] == pytest.approx(0.0)


def test_han_d3_d4_null_invariance() -> None:
    # D3: mc=100, m¬c=1000, ¬mc=1000 ; D4: mc=1000, m¬c=1000, ¬mc=1000 -- Kulc 0.09 and 0.5
    d3 = measures.compute(100, 1100, 1100, 100 + 1000 + 1000 + 100_000).iloc[0]
    d4 = measures.compute(1000, 2000, 2000, 1000 + 1000 + 1000 + 100_000).iloc[0]
    assert d3["kulczynski"] == pytest.approx(0.09, abs=0.005)
    assert d4["kulczynski"] == pytest.approx(0.5)


def test_chi2_matches_scipy() -> None:
    n_ab, n_a, n_b, n = 30, 80, 60, 400
    chi2, p = measures.chi_square(n_ab, n_a, n_b, n)
    table = np.array([[30, 50], [30, 290]])
    ref = stats.chi2_contingency(table, correction=False)
    assert float(chi2) == pytest.approx(ref.statistic)
    assert float(p) == pytest.approx(ref.pvalue)


def test_conviction_infinite_when_conf_one() -> None:
    r = measures.compute(10, 10, 50, 100).iloc[0]
    assert np.isinf(r["conviction"])


@settings(max_examples=200, deadline=None)
@given(st.integers(1, 200), st.integers(0, 200), st.integers(0, 200), st.integers(0, 2000), st.integers(1, 50))
def test_null_invariance_property(ab: int, a_only: int, b_only: int, rest: int, factor: int) -> None:
    a, b = ab + a_only, ab + b_only
    n = ab + a_only + b_only + rest
    base = measures.compute(ab, a, b, n).iloc[0]
    more = measures.compute(ab, a, b, n * (1 + factor)).iloc[0]
    for m in measures.NULL_INVARIANT:
        assert more[m] == pytest.approx(base[m])
    # lift never decreases when null transactions are added
    assert more["lift"] >= base["lift"] - 1e-12


def test_bh_matches_scipy() -> None:
    rng = np.random.default_rng(0)
    p = rng.uniform(size=200) ** 3
    assert np.allclose(measures.benjamini_hochberg(p), stats.false_discovery_control(p, method="bh"))
    adj = measures.bonferroni(p)
    assert np.allclose(adj, np.minimum(p * 200, 1))
    # larger m is never less conservative
    assert (measures.benjamini_hochberg(p, 1000) >= measures.benjamini_hochberg(p) - 1e-15).all()


def test_rules_textbook() -> None:
    db = [[1, 2, 5], [2, 4], [2, 3], [1, 2, 4], [1, 3], [2, 3], [1, 3], [1, 2, 3, 5], [1, 2, 3]]
    its = fpgrowth(db, 2 / 9)
    r = generate(its, 9, 0.7)
    got = {(a, c) for a, c in zip(r["antecedent"], r["consequent"], strict=True)}
    # Han §6.2.2 example for {I1, I2, I5}: 3 rules with 100% confidence
    assert {((1, 5), (2,)), ((2, 5), (1,)), ((5,), (1, 2))} <= got
    assert ((1, 2), (5,)) not in got  # confidence 50%


@settings(max_examples=40, deadline=None)
@given(
    st.lists(st.lists(st.sampled_from("abcdefg"), min_size=1, max_size=5), min_size=3, max_size=30),
    st.sampled_from([0.1, 0.2, 0.3]),
    st.sampled_from([0.0, 0.3, 0.5, 0.8]),
)
def test_rules_match_mlxtend(db: list[list[str]], ms: float, mc: float) -> None:
    td = transactions.from_baskets(db)
    ours = generate(fpgrowth(td.baskets, ms), td.n_transactions, mc, td.items)
    fi = mlx_fpgrowth(td.dense_frame(), min_support=ms, use_colnames=True)
    if len(fi) == 0 or fi["itemsets"].map(len).max() < 2:
        assert len(ours) == 0
        return
    theirs = association_rules(fi, metric="confidence", min_threshold=mc, num_itemsets=td.n_transactions)
    # mlxtend compares in floating point; drop rules whose confidence is within 1e-9 of the threshold
    theirs = theirs[(theirs["confidence"] - mc).abs() > 1e-9]
    ours_cmp = ours[(ours["confidence"] - mc).abs() > 1e-9]
    tk = {(tuple(sorted(a)), tuple(sorted(c))) for a, c in zip(theirs["antecedents"], theirs["consequents"], strict=True)}
    assert rule_keys(ours_cmp) == tk
    if len(theirs):
        m = theirs.assign(k=[(tuple(sorted(a)), tuple(sorted(c))) for a, c in zip(theirs["antecedents"], theirs["consequents"], strict=True)]).set_index("k")
        o = ours_cmp.assign(k=list(zip(ours_cmp["antecedent_codes"], ours_cmp["consequent_codes"], strict=True))).set_index("k")
        for col in ("support", "confidence", "lift", "leverage"):
            assert np.allclose(o.loc[m.index, col].to_numpy(), m[col].to_numpy())
        for col in ("kulczynski", "jaccard"):
            if col in m:
                assert np.allclose(o.loc[m.index, col].to_numpy(), m[col].to_numpy())


def test_generate_empty() -> None:
    r = generate({(0,): 3}, 5, 0.5)
    assert isinstance(r, pd.DataFrame) and len(r) == 0
