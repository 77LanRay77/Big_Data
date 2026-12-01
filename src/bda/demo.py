"""Pure functions behind the Streamlit demo (kept here so they can be unit-tested)."""
from __future__ import annotations

import pandas as pd

from . import config, measures
from .fim import fpgrowth
from .rules import describe, generate
from .transactions import build

SEGMENTS: tuple[str, ...] = ("All", "United Kingdom", "Overseas", "Normal months", "Festive (Sep-Nov)")
SORTABLE: tuple[str, ...] = tuple(m for m in measures.MEASURES)
MIN_SUP_CHOICES: tuple[float, ...] = (0.05, 0.03, 0.02, 0.015, 0.01, 0.0075, 0.005)
MAX_LEN: int = 4  # keeps interactive mining bounded on small segments (docs/decisions.md D19)


def segment_frame(df: pd.DataFrame, segment: str) -> pd.DataFrame:
    month = df["InvoiceDate"].dt.month
    if segment == "All":
        return df
    if segment == "United Kingdom":
        return df[df["Country"] == "United Kingdom"]
    if segment == "Overseas":
        return df[df["Country"] != "United Kingdom"]
    if segment == "Normal months":
        return df[~month.isin(config.FESTIVE_MONTHS)]
    if segment == "Festive (Sep-Nov)":
        return df[month.isin(config.FESTIVE_MONTHS)]
    raise ValueError(f"unknown segment {segment!r}")


def min_sup_floor(n_invoices: int, min_count: int = 15) -> float:
    """Smallest allowed min_sup so that a rule needs at least ``min_count`` invoices."""
    return min_count / max(n_invoices, 1)


def mine_rules(df: pd.DataFrame, min_sup: float, min_conf: float, desc: dict[str, str]) -> pd.DataFrame:
    td = build(df)
    its = fpgrowth(td.baskets, min_sup, max_len=MAX_LEN)
    r = generate(its, td.n_transactions, min_conf, td.items)
    if len(r) == 0:
        return r
    r["rule"] = describe(r, desc)
    r["antecedent_text"] = r["antecedent_codes"].map(lambda t: " + ".join(desc.get(c, c) for c in t))
    r["consequent_text"] = r["consequent_codes"].map(lambda t: " + ".join(desc.get(c, c) for c in t))
    return r


def filter_rules(r: pd.DataFrame, query: str, side: str = "either") -> pd.DataFrame:
    if not query or len(r) == 0:
        return r
    q = query.strip().upper()
    in_a = r["antecedent_text"].str.upper().str.contains(q, regex=False) | r["antecedent_codes"].map(lambda t: q in t)
    in_c = r["consequent_text"].str.upper().str.contains(q, regex=False) | r["consequent_codes"].map(lambda t: q in t)
    mask = {"antecedent": in_a, "consequent": in_c, "either": in_a | in_c}[side]
    return r[mask]


def sort_rules(r: pd.DataFrame, by: str, ascending: bool = False) -> pd.DataFrame:
    if by not in r.columns:
        raise KeyError(by)
    return r.sort_values(by, ascending=ascending, kind="mergesort")
