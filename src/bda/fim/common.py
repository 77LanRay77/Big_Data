"""Shared types and helpers for frequent itemset mining."""
from __future__ import annotations

import math
from collections import Counter
from collections.abc import Iterable, Sequence

import pandas as pd

# itemset (sorted tuple of item ids) -> absolute support count
Itemsets = dict[tuple[int, ...], int]
Transactions = Sequence[Sequence[int]]


def min_count_for(min_sup: float, n: int) -> int:
    """Smallest integer count c such that c / n >= min_sup (same float test as mlxtend)."""
    if not 0 < min_sup <= 1:
        raise ValueError("min_sup must be in (0, 1]")
    c = max(1, math.ceil(min_sup * n))
    while c > 1 and (c - 1) / n >= min_sup:
        c -= 1
    while c / n < min_sup:
        c += 1
    return c


def item_counts(transactions: Iterable[Iterable[int]]) -> Counter[int]:
    cnt: Counter[int] = Counter()
    for t in transactions:
        cnt.update(set(t))
    return cnt


def tidset_bitsets(transactions: Transactions) -> dict[int, int]:
    """Vertical layout: item -> Python int whose bit t is set iff item in transaction t."""
    bits: dict[int, int] = {}
    for tid, t in enumerate(transactions):
        b = 1 << tid
        for i in set(t):
            bits[i] = bits.get(i, 0) | b
    return bits


def to_frame(itemsets: Itemsets, n: int, labels: Sequence[str] | None = None) -> pd.DataFrame:
    """Convert to a DataFrame shaped like mlxtend output (support, itemsets[frozenset])."""
    rows = []
    for k, c in itemsets.items():
        items = frozenset(labels[i] for i in k) if labels is not None else frozenset(k)
        rows.append((c / n, items, len(k), c))
    df = pd.DataFrame(rows, columns=["support", "itemsets", "length", "count"])
    return df.sort_values(["length", "support"], ascending=[True, False], ignore_index=True)


def brute_force(transactions: Transactions, min_count: int, max_len: int | None = None) -> Itemsets:
    """Reference implementation by full enumeration (only for tiny test inputs)."""
    from itertools import combinations

    cnt: Counter[tuple[int, ...]] = Counter()
    for t in transactions:
        s = sorted(set(t))
        top = len(s) if max_len is None else min(len(s), max_len)
        for k in range(1, top + 1):
            cnt.update(combinations(s, k))
    return {k: v for k, v in cnt.items() if v >= min_count}
