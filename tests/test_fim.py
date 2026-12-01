from __future__ import annotations

import pandas as pd
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from mlxtend.frequent_patterns import apriori as mlx_apriori
from mlxtend.frequent_patterns import fpgrowth as mlx_fpgrowth

from bda import transactions
from bda.fim import ALGORITHMS, apriori, eclat, fpgrowth, min_count_for, to_frame
from bda.fim.apriori import generate_candidates
from bda.fim.common import brute_force
from bda.fim.condensed import closed_itemsets, compression, maximal_itemsets
from bda.fim.fpgrowth import FPTree
from bda.mining import compare, mlxtend_to_itemsets

# Han, Kamber & Pei, Table 6.1 (AllElectronics): I1..I5 -> 1..5
HAN_DB = [[1, 2, 5], [2, 4], [2, 3], [1, 2, 4], [1, 3], [2, 3], [1, 3], [1, 2, 3, 5], [1, 2, 3]]


def test_min_count_for() -> None:
    assert min_count_for(0.2, 10) == 2
    assert min_count_for(0.21, 10) == 3
    assert min_count_for(0.01, 19773) == 198
    assert min_count_for(1.0, 7) == 7
    # float edge case: 0.1 * 30 = 3.0000000000000004 in floating point
    assert min_count_for(0.1, 30) == 3
    with pytest.raises(ValueError):
        min_count_for(0.0, 10)


@pytest.mark.parametrize("name", list(ALGORITHMS))
def test_textbook_example(name: str) -> None:
    res = ALGORITHMS[name](HAN_DB, 2 / 9)
    assert res[(1, 2, 3)] == 2
    assert res[(1, 2, 5)] == 2
    assert (1, 2, 3, 5) not in res
    assert len([k for k in res if len(k) == 2]) == 6
    assert len(res) == 13


def test_candidate_generation_prunes() -> None:
    prev = [(1, 2), (1, 3), (1, 5), (2, 3), (2, 4), (2, 5)]
    cands = generate_candidates(prev, set(prev))
    # {1,3,5} pruned because {3,5} infrequent; {2,3,4} pruned ({3,4}); {2,4,5} pruned ({4,5})
    assert sorted(cands) == [(1, 2, 3), (1, 2, 5)]


def test_fptree_shares_prefixes() -> None:
    tree = FPTree(((t, 1) for t in HAN_DB), 2)
    # textbook FP-tree for this DB has 10 nodes (excluding the root)
    assert tree.n_nodes == 10
    assert tree.counts[2] == 7
    base = tree.conditional_base(5)
    assert sorted((sorted(p), w) for p, w in base) == [([1, 2], 1), ([1, 2, 3], 1)]


def test_empty_and_degenerate() -> None:
    for fn in ALGORITHMS.values():
        assert fn([], 0.5) == {}
        assert fn([[1]], 1.0) == {(1,): 1}
        assert fn([[1, 1, 2]], 1.0) == {(1,): 1, (2,): 1, (1, 2): 1}


transactions_st = st.lists(st.lists(st.integers(0, 9), max_size=7), min_size=1, max_size=40)
min_sup_st = st.sampled_from([0.05, 0.1, 0.15, 0.25, 0.4, 0.6])


@settings(max_examples=150, deadline=None)
@given(transactions_st, min_sup_st)
def test_property_all_algorithms_match_bruteforce(db: list[list[int]], ms: float) -> None:
    ref = brute_force(db, min_count_for(ms, len(db)))
    assert apriori(db, ms) == ref
    assert fpgrowth(db, ms) == ref
    assert eclat(db, ms) == ref
    assert eclat(db, ms, mode="diffset") == ref


@settings(max_examples=60, deadline=None)
@given(transactions_st, min_sup_st, st.integers(1, 3))
def test_property_max_len(db: list[list[int]], ms: float, max_len: int) -> None:
    ref = {k: v for k, v in brute_force(db, min_count_for(ms, len(db))).items() if len(k) <= max_len}
    for fn in ALGORITHMS.values():
        assert fn(db, ms, max_len=max_len) == ref


@settings(max_examples=60, deadline=None)
@given(transactions_st, min_sup_st)
def test_property_anti_monotone_and_condensed(db: list[list[int]], ms: float) -> None:
    res = fpgrowth(db, ms)
    for k, c in res.items():
        for m in range(len(k)):
            sub = k[:m] + k[m + 1 :]
            if sub:
                assert res[sub] >= c
    closed, maximal = closed_itemsets(res), maximal_itemsets(res)
    assert set(maximal) <= set(closed) <= set(res)
    # closed sets are lossless: every support equals the max support of a closed superset
    for k, c in res.items():
        assert c == max(v for s, v in closed.items() if set(k) <= set(s))
    comp = compression(res)
    assert comp["closed"] == len(closed) and comp["maximal"] == len(maximal)


@settings(max_examples=40, deadline=None)
@given(st.lists(st.lists(st.sampled_from("abcdef"), min_size=1, max_size=5), min_size=2, max_size=25), min_sup_st)
def test_property_matches_mlxtend(db: list[list[str]], ms: float) -> None:
    td = transactions.from_baskets(db)
    frame = td.dense_frame()
    ours = fpgrowth(td.baskets, ms)
    for fn in (mlx_apriori, mlx_fpgrowth):
        theirs, err = mlxtend_to_itemsets(fn(frame, min_support=ms, use_colnames=True), td.items, td.n_transactions)
        assert err < 1e-12
        assert compare(ours, theirs) == {"only_left": 0, "only_right": 0, "support_mismatch": 0}


def test_condensed_example() -> None:
    db = [[1, 2, 3], [1, 2, 3], [1, 2], [4]]
    res = brute_force(db, 1)
    closed = closed_itemsets(res)
    assert set(closed) == {(1, 2, 3), (1, 2), (4,)}
    assert set(maximal_itemsets(res)) == {(1, 2, 3), (4,)}


def test_to_frame_labels() -> None:
    df = to_frame({(0,): 2, (0, 1): 1}, 4, ["x", "y"])
    assert isinstance(df, pd.DataFrame)
    assert df.loc[df["length"] == 2, "itemsets"].iloc[0] == frozenset({"x", "y"})
    assert df["support"].tolist() == [0.5, 0.25]


@pytest.mark.slow
def test_real_data_equivalence_2pct() -> None:
    from conftest import requires_data

    from bda import config

    if not config.CLEAN_CACHE.exists():
        pytest.skip("run `make data` first")
    _ = requires_data
    td = transactions.build(pd.read_pickle(config.CLEAN_CACHE))
    theirs, _err = mlxtend_to_itemsets(mlx_fpgrowth(td.to_frame(), min_support=0.02, use_colnames=True), td.items, td.n_transactions)
    for fn in ALGORITHMS.values():
        assert compare(fn(td.baskets, 0.02), theirs) == {"only_left": 0, "only_right": 0, "support_mismatch": 0}
