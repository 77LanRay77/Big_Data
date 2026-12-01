"""Closed and maximal frequent itemsets derived from a complete frequent-itemset collection.

By anti-monotonicity it suffices to look at immediate supersets:
* X is **closed**  iff no frequent superset X∪{y} has the same support.
* X is **maximal** iff no superset X∪{y} is frequent.
"""
from __future__ import annotations

from .common import Itemsets


def _flags(itemsets: Itemsets) -> tuple[set[tuple[int, ...]], set[tuple[int, ...]]]:
    not_closed: set[tuple[int, ...]] = set()
    not_maximal: set[tuple[int, ...]] = set()
    for s, c in itemsets.items():
        if len(s) < 2:
            continue
        for m in range(len(s)):
            sub = s[:m] + s[m + 1 :]
            not_maximal.add(sub)
            if itemsets.get(sub) == c:
                not_closed.add(sub)
    return not_closed, not_maximal


def closed_itemsets(itemsets: Itemsets) -> Itemsets:
    nc, _ = _flags(itemsets)
    return {k: v for k, v in itemsets.items() if k not in nc}


def maximal_itemsets(itemsets: Itemsets) -> Itemsets:
    _, nm = _flags(itemsets)
    return {k: v for k, v in itemsets.items() if k not in nm}


def compression(itemsets: Itemsets) -> dict[str, float]:
    nc, nm = _flags(itemsets)
    n = len(itemsets)
    n_closed = n - len(nc & itemsets.keys())
    n_max = n - len(nm & itemsets.keys())
    return {
        "frequent": n,
        "closed": n_closed,
        "maximal": n_max,
        "closed_ratio": n_closed / n if n else 1.0,
        "maximal_ratio": n_max / n if n else 1.0,
        "closed_compression": n / n_closed if n_closed else 1.0,
        "maximal_compression": n / n_max if n_max else 1.0,
    }
