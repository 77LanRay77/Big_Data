"""Association rule generation from frequent itemsets (own implementation)."""
from __future__ import annotations

from collections.abc import Sequence
from itertools import combinations

import numpy as np
import pandas as pd

from . import measures
from .fim import Itemsets


def generate(itemsets: Itemsets, n: int, min_conf: float = 0.5, labels: Sequence[str] | None = None, max_consequent: int | None = None) -> pd.DataFrame:
    """All rules X -> Y with X ∪ Y frequent, X, Y non-empty and disjoint, conf >= min_conf.

    Uses the confidence anti-monotonicity in the consequent: if X -> Y fails, any rule
    X' -> Y' with Y ⊂ Y' (same itemset) fails too, so consequents grow level-wise.
    """
    ants: list[tuple[int, ...]] = []
    cons: list[tuple[int, ...]] = []
    n_ab: list[int] = []
    n_a: list[int] = []
    n_b: list[int] = []
    for z, cz in itemsets.items():
        if len(z) < 2:
            continue
        zset = set(z)
        level: list[tuple[int, ...]] = [(i,) for i in z]
        k = 1
        while level and k < len(z) and (max_consequent is None or k <= max_consequent):
            ok: list[tuple[int, ...]] = []
            for y in level:
                x = tuple(sorted(zset.difference(y)))
                cx = itemsets[x]
                if cz / cx >= min_conf:
                    ok.append(y)
                    ants.append(x)
                    cons.append(y)
                    n_ab.append(cz)
                    n_a.append(cx)
                    n_b.append(itemsets[y])
            ok_set = set(ok)
            nxt: set[tuple[int, ...]] = set()
            for a, b in combinations(sorted(ok), 2):
                if a[:-1] == b[:-1]:
                    c = a + (b[-1],)
                    if all(c[:m] + c[m + 1 :] in ok_set for m in range(len(c))):
                        nxt.add(c)
            level = sorted(nxt)
            k += 1
    m = measures.compute(np.array(n_ab), np.array(n_a), np.array(n_b), n)
    df = pd.DataFrame({"antecedent": ants, "consequent": cons, "n_ab": n_ab, "n_a": n_a, "n_b": n_b})
    df = pd.concat([df, m], axis=1)
    df["n"] = n
    df["length"] = df["antecedent"].map(len) + df["consequent"].map(len)
    if labels is not None:
        df["antecedent_codes"] = df["antecedent"].map(lambda t: tuple(labels[i] for i in t))
        df["consequent_codes"] = df["consequent"].map(lambda t: tuple(labels[i] for i in t))
    return df.sort_values(["lift", "confidence"], ascending=False, ignore_index=True)


def describe(df: pd.DataFrame, desc: dict[str, str]) -> pd.Series:
    def name(codes: tuple[str, ...]) -> str:
        return " + ".join(desc.get(c, c) for c in codes)

    return df["antecedent_codes"].map(name) + "  ->  " + df["consequent_codes"].map(name)


def rule_keys(df: pd.DataFrame) -> set[tuple[tuple[str, ...], tuple[str, ...]]]:
    return set(zip(df["antecedent_codes"], df["consequent_codes"], strict=True))
