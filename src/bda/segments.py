"""Segment-wise rule mining and comparison."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy import stats

from . import measures
from .fim import fpgrowth
from .rules import describe, generate
from .transactions import build

RuleKey = tuple[tuple[str, ...], tuple[str, ...]]


@dataclass
class SegmentRules:
    name: str
    n_invoices: int
    rules: pd.DataFrame
    item_support: pd.Series

    @property
    def keys(self) -> set[RuleKey]:
        return set(zip(self.rules["antecedent_codes"], self.rules["consequent_codes"], strict=True))


def mine_segment(df: pd.DataFrame, name: str, min_sup: float, min_conf: float, desc: dict[str, str] | None = None, max_len: int | None = None) -> SegmentRules:
    """Mine rules inside one segment. ``max_len`` caps itemset length: small segments
    (e.g. a single month, ~800 invoices) combined with 1,000-item wholesale baskets make
    the number of frequent itemsets explode at low absolute counts (docs/decisions.md D19)."""
    td = build(df)
    its = fpgrowth(td.baskets, min_sup, max_len=max_len)
    r = generate(its, td.n_transactions, min_conf, td.items)
    r["rule_text"] = describe(r, desc or {}) if len(r) else pd.Series(dtype=str)
    sup = pd.Series(np.asarray(td.matrix.sum(axis=0)).ravel() / td.n_transactions, index=td.items)
    return SegmentRules(name, td.n_transactions, r, sup)


def jaccard(a: set, b: set) -> float:
    return len(a & b) / len(a | b) if a | b else 1.0


def compare_pair(a: SegmentRules, b: SegmentRules) -> dict[str, object]:
    ka, kb = a.keys, b.keys
    return {
        "segment_a": a.name,
        "segment_b": b.name,
        "invoices_a": a.n_invoices,
        "invoices_b": b.n_invoices,
        "rules_a": len(ka),
        "rules_b": len(kb),
        "common": len(ka & kb),
        "only_a": len(ka - kb),
        "only_b": len(kb - ka),
        "jaccard": jaccard(ka, kb),
        "item_jaccard": jaccard(set(a.rules["antecedent_codes"].explode()) | set(a.rules["consequent_codes"].explode()), set(b.rules["antecedent_codes"].explode()) | set(b.rules["consequent_codes"].explode())),
    }


def rule_counts_in(df: pd.DataFrame, keys: list[RuleKey]) -> pd.DataFrame:
    """Absolute counts (n_ab, n_a, n_b, n) of given rules inside another transaction set."""
    baskets = df.groupby("InvoiceNo")["StockCode"].agg(frozenset)
    n = len(baskets)
    item_tids: dict[str, set[int]] = {}
    for tid, b in enumerate(baskets):
        for i in b:
            item_tids.setdefault(i, set()).add(tid)

    def cnt(items: tuple[str, ...]) -> int:
        sets = [item_tids.get(i, set()) for i in items]
        if not sets:
            return n
        sets.sort(key=len)
        acc = set(sets[0])
        for s in sets[1:]:
            acc &= s
        return len(acc)

    rows = [{"antecedent_codes": a, "consequent_codes": c, "n_ab": cnt(a + c), "n_a": cnt(a), "n_b": cnt(c), "n": n} for a, c in keys]
    return pd.DataFrame(rows)


def unique_rules_with_test(a: SegmentRules, b_df: pd.DataFrame, top: int = 15) -> pd.DataFrame:
    """Rules found only in segment A, with their counts in segment B and a two-proportion
    z-test on the itemset support (H0: equal support), BH-corrected over the rules tested."""
    keys = list(a.keys - set())  # all rules of A
    ra = a.rules.set_index(["antecedent_codes", "consequent_codes"])
    cb = rule_counts_in(b_df, keys).set_index(["antecedent_codes", "consequent_codes"])
    out = ra[["rule_text", "n_ab", "n_a", "n_b", "support", "confidence", "lift", "kulczynski"]].join(cb, rsuffix="_other")
    out["support_other"] = out["n_ab_other"] / out["n"]
    with np.errstate(divide="ignore", invalid="ignore"):
        out["confidence_other"] = np.where(out["n_a_other"] > 0, out["n_ab_other"] / out["n_a_other"], np.nan)
    p1, p2 = out["n_ab"] / a.n_invoices, out["support_other"]
    pooled = (out["n_ab"] + out["n_ab_other"]) / (a.n_invoices + out["n"])
    se = np.sqrt(pooled * (1 - pooled) * (1 / a.n_invoices + 1 / out["n"]))
    z = (p1 - p2) / se
    out["z"] = z
    out["p"] = 2 * stats.norm.sf(np.abs(z))
    out["p_bh"] = measures.benjamini_hochberg(out["p"].to_numpy())
    out["support_ratio"] = p1 / p2.replace(0, np.nan)
    return out.reset_index()
