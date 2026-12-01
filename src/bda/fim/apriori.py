"""Level-wise Apriori with anti-monotone pruning and bitset support counting.

Support counting uses vertical bitsets (Python arbitrary-precision ints):
tidset(X ∪ {y}) = tidset(X) & tidset({y}) and support = popcount.
Rationale (docs/algorithms.md): with ~20k transactions a tidset is ~2.5 KB and the
AND + popcount runs in C, which beats a pure-Python hash tree that has to walk every
transaction's k-subsets (C(26,k) per average basket, C(1108,k) for the largest one).
"""
from __future__ import annotations

from .common import Itemsets, Transactions, min_count_for, tidset_bitsets


def generate_candidates(prev: list[tuple[int, ...]], prev_set: set[tuple[int, ...]]) -> list[tuple[int, ...]]:
    """F(k-1) x F(k-1) join on a common (k-2)-prefix, then prune by anti-monotonicity."""
    out: list[tuple[int, ...]] = []
    prev = sorted(prev)
    n = len(prev)
    i = 0
    while i < n:
        prefix = prev[i][:-1]
        j = i
        while j < n and prev[j][:-1] == prefix:
            j += 1
        block = prev[i:j]
        for a in range(len(block)):
            for b in range(a + 1, len(block)):
                cand = block[a] + (block[b][-1],)
                # every (k-1)-subset must be frequent; the two generators already are
                k = len(cand)
                if all(cand[:m] + cand[m + 1 :] in prev_set for m in range(k - 2)):
                    out.append(cand)
        i = j
    return out


def apriori(transactions: Transactions, min_sup: float, max_len: int | None = None) -> Itemsets:
    n = len(transactions)
    if n == 0:
        return {}
    min_count = min_count_for(min_sup, n)
    bits = tidset_bitsets(transactions)
    singles = {i: b for i, b in bits.items() if b.bit_count() >= min_count}
    result: Itemsets = {(i,): b.bit_count() for i, b in singles.items()}
    level: dict[tuple[int, ...], int] = {(i,): b for i, b in singles.items()}
    k = 1
    while level and (max_len is None or k < max_len):
        cands = generate_candidates(list(level), set(level))
        nxt: dict[tuple[int, ...], int] = {}
        for c in cands:
            tb = level[c[:-1]] & singles[c[-1]]
            cnt = tb.bit_count()
            if cnt >= min_count:
                nxt[c] = tb
                result[c] = cnt
        level = nxt
        k += 1
    return result
