"""Temporal stability of rules: train/validation split and month-by-month mining."""
from __future__ import annotations

import pandas as pd

from . import measures
from .segments import RuleKey, jaccard, mine_segment, rule_counts_in


def split_by_date(df: pd.DataFrame, cutoff: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    t = pd.Timestamp(cutoff)
    return df[df["InvoiceDate"] < t], df[df["InvoiceDate"] >= t]


def holdout_validation(train: pd.DataFrame, test: pd.DataFrame, min_sup: float, min_conf: float, desc: dict[str, str] | None = None, max_len: int | None = None) -> tuple[pd.DataFrame, dict[str, float]]:
    seg = mine_segment(train, "train", min_sup, min_conf, desc, max_len=max_len)
    keys = list(zip(seg.rules["antecedent_codes"], seg.rules["consequent_codes"], strict=True))
    ct = rule_counts_in(test, keys)
    m = measures.compute(ct["n_ab"], ct["n_a"], ct["n_b"], ct["n"])
    val = pd.concat([ct[["antecedent_codes", "consequent_codes"]], m[["support", "confidence", "lift", "kulczynski"]].add_suffix("_test")], axis=1)
    tr = seg.rules[["antecedent_codes", "consequent_codes", "rule_text", "support", "confidence", "lift", "kulczynski"]].rename(columns=lambda c: c if c in ("antecedent_codes", "consequent_codes", "rule_text") else c + "_train")
    out = tr.merge(val, on=["antecedent_codes", "consequent_codes"])
    out["support_holds"] = out["support_test"] >= min_sup
    out["confidence_holds"] = out["confidence_test"] >= min_conf
    out["both_hold"] = out["support_holds"] & out["confidence_holds"]
    out["lift_gt_1_test"] = out["lift_test"] > 1
    test_seg = mine_segment(test, "test", min_sup, min_conf, max_len=max_len)
    summary = {
        "train_invoices": seg.n_invoices,
        "test_invoices": test_seg.n_invoices,
        "train_rules": len(out),
        "support_holds": float(out["support_holds"].mean()),
        "confidence_holds": float(out["confidence_holds"].mean()),
        "both_hold": float(out["both_hold"].mean()),
        "lift_gt_1_in_test": float(out["lift_gt_1_test"].mean()),
        "median_conf_change": float((out["confidence_test"] - out["confidence_train"]).median()),
        "median_support_ratio": float((out["support_test"] / out["support_train"]).median()),
        "test_rules_mined": len(test_seg.keys),
        "jaccard_train_vs_test_mined": jaccard(set(keys), test_seg.keys),
        "new_rules_in_test": len(test_seg.keys - set(keys)),
    }
    return out, summary


def monthly_rules(df: pd.DataFrame, min_sup: float, min_conf: float, max_len: int | None = 4) -> dict[str, set[RuleKey]]:
    out: dict[str, set[RuleKey]] = {}
    for month, g in df.groupby(df["InvoiceDate"].dt.to_period("M")):
        out[str(month)] = mine_segment(g, str(month), min_sup, min_conf, max_len=max_len).keys
    return out


def monthly_tracking(df: pd.DataFrame, keys: list[RuleKey]) -> pd.DataFrame:
    """Confidence of fixed rules in every month."""
    rows = []
    for month, g in df.groupby(df["InvoiceDate"].dt.to_period("M")):
        ct = rule_counts_in(g, keys)
        m = measures.compute(ct["n_ab"], ct["n_a"], ct["n_b"], ct["n"])
        for (a, c), conf, sup in zip(keys, m["confidence"], m["support"], strict=True):
            rows.append({"month": str(month), "antecedent_codes": a, "consequent_codes": c, "confidence": conf, "support": sup})
    return pd.DataFrame(rows)
