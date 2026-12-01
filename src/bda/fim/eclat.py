"""Eclat: depth-first search over the vertical (tidset) layout.

Two representations:
* ``tidset``  – each node stores the bitset of transactions containing it.
* ``diffset`` – dEclat (Zaki & Gouda 2003): a node stores d(PX) = t(P) \\ t(PX);
  support(PXY) = support(PX) - |d(PXY)| with d(PXY) = d(PY) \\ d(PX).
"""
from __future__ import annotations

from .common import Itemsets, Transactions, min_count_for, tidset_bitsets


def _eclat_tidset(prefix: tuple[int, ...], items: list[tuple[int, int, int]], min_count: int, out: Itemsets, max_len: int | None) -> None:
    # items: (item, bitset, count)
    for idx, (i, bi, ci) in enumerate(items):
        p = prefix + (i,)
        out[p] = ci
        if max_len is not None and len(p) >= max_len:
            continue
        ext: list[tuple[int, int, int]] = []
        for j, bj, _ in items[idx + 1 :]:
            b = bi & bj
            c = b.bit_count()
            if c >= min_count:
                ext.append((j, b, c))
        if ext:
            _eclat_tidset(p, ext, min_count, out, max_len)


def _eclat_diffset(prefix: tuple[int, ...], items: list[tuple[int, int, int]], min_count: int, out: Itemsets, max_len: int | None) -> None:
    # items: (item, diffset relative to prefix, count)
    for idx, (i, di, ci) in enumerate(items):
        p = prefix + (i,)
        out[p] = ci
        if max_len is not None and len(p) >= max_len:
            continue
        ext: list[tuple[int, int, int]] = []
        for j, dj, _ in items[idx + 1 :]:
            d = dj & ~di
            c = ci - d.bit_count()
            if c >= min_count:
                ext.append((j, d, c))
        if ext:
            _eclat_diffset(p, ext, min_count, out, max_len)


def eclat(transactions: Transactions, min_sup: float, max_len: int | None = None, mode: str = "tidset") -> Itemsets:
    n = len(transactions)
    if n == 0:
        return {}
    min_count = min_count_for(min_sup, n)
    bits = tidset_bitsets(transactions)
    # ascending support order keeps intermediate tidsets small (Zaki 2000)
    singles = sorted(((i, b, b.bit_count()) for i, b in bits.items() if b.bit_count() >= min_count), key=lambda x: (x[2], x[0]))
    out: Itemsets = {}
    if mode == "tidset":
        _eclat_tidset((), singles, min_count, out, max_len)
    elif mode == "diffset":
        full = (1 << n) - 1
        # first level: tidsets; second level onwards switch to diffsets
        for idx, (i, bi, ci) in enumerate(singles):
            out[(i,)] = ci
            if max_len is not None and max_len <= 1:
                continue
            ext = []
            for j, bj, _ in singles[idx + 1 :]:
                d = bi & ~bj & full  # t(i) \ t(j) = d(ij)
                c = ci - d.bit_count()
                if c >= min_count:
                    ext.append((j, d, c))
            if ext:
                _eclat_diffset((i,), ext, min_count, out, max_len)
    else:
        raise ValueError(f"unknown mode {mode!r}")
    return {tuple(sorted(k)): v for k, v in out.items()}
