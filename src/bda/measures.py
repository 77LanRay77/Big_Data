"""Interestingness measures for association rules A -> B, computed from counts.

Every function takes absolute counts n_ab, n_a, n_b and total N (numpy arrays or scalars)
so that null-transaction experiments only need to change N.
Definitions follow Han, Kamber & Pei (2011) §6.3 and Tan, Kumar & Srivastava (2002).
"""
from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from scipy import stats

ArrayLike = Any

NULL_INVARIANT: tuple[str, ...] = ("all_confidence", "max_confidence", "kulczynski", "cosine", "imbalance_ratio", "jaccard")
MEASURES: tuple[str, ...] = (
    "support",
    "confidence",
    "lift",
    "leverage",
    "conviction",
    "kulczynski",
    "imbalance_ratio",
    "all_confidence",
    "max_confidence",
    "cosine",
    "jaccard",
    "chi2",
)


def _f(x: ArrayLike) -> np.ndarray:
    return np.asarray(x, dtype=float)


def contingency(n_ab: ArrayLike, n_a: ArrayLike, n_b: ArrayLike, n: ArrayLike) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """2x2 table cells: (AB, A¬B, ¬AB, ¬A¬B)."""
    ab, a, b, nn = _f(n_ab), _f(n_a), _f(n_b), _f(n)
    return ab, a - ab, b - ab, nn - a - b + ab


def chi_square(n_ab: ArrayLike, n_a: ArrayLike, n_b: ArrayLike, n: ArrayLike) -> tuple[np.ndarray, np.ndarray]:
    """Pearson χ² (no continuity correction, df = 1) and its p-value."""
    ab, a_nb, na_b, na_nb = contingency(n_ab, n_a, n_b, n)
    a, b, nn = _f(n_a), _f(n_b), _f(n)
    denom = a * b * (nn - a) * (nn - b)
    with np.errstate(divide="ignore", invalid="ignore"):
        chi2 = np.where(denom > 0, nn * (ab * na_nb - a_nb * na_b) ** 2 / denom, 0.0)
    return chi2, stats.chi2.sf(chi2, df=1)


def compute(n_ab: ArrayLike, n_a: ArrayLike, n_b: ArrayLike, n: ArrayLike) -> pd.DataFrame:
    ab, a, b, nn = _f(n_ab), _f(n_a), _f(n_b), _f(n)
    s_ab, s_a, s_b = ab / nn, a / nn, b / nn
    conf = ab / a
    conf_rev = ab / b
    with np.errstate(divide="ignore", invalid="ignore"):
        conviction = np.where(conf < 1, (1 - s_b) / (1 - conf), np.inf)
    chi2, p = chi_square(ab, a, b, nn)
    out = {
        "support": s_ab,
        "antecedent_support": s_a,
        "consequent_support": s_b,
        "confidence": conf,
        "lift": conf / s_b,
        "leverage": s_ab - s_a * s_b,
        "conviction": conviction,
        "kulczynski": 0.5 * (conf + conf_rev),
        "imbalance_ratio": np.abs(a - b) / (a + b - ab),
        "all_confidence": ab / np.maximum(a, b),
        "max_confidence": np.maximum(conf, conf_rev),
        "cosine": ab / np.sqrt(a * b),
        "jaccard": ab / (a + b - ab),
        "chi2": chi2,
        "chi2_p": p,
    }
    return pd.DataFrame({k: np.atleast_1d(v) for k, v in out.items()})


def bonferroni(p: ArrayLike, m: int | None = None) -> np.ndarray:
    pv = _f(p)
    m = len(pv) if m is None else m
    return np.minimum(pv * m, 1.0)


def benjamini_hochberg(p: ArrayLike, m: int | None = None) -> np.ndarray:
    """BH-adjusted p-values (step-up, monotone), m = number of hypotheses."""
    pv = _f(p)
    n = len(pv)
    m = n if m is None else m
    if n == 0:
        return pv
    order = np.argsort(pv)
    ranked = pv[order] * m / np.arange(1, n + 1)
    adj = np.minimum.accumulate(ranked[::-1])[::-1]
    out = np.empty(n)
    out[order] = np.minimum(adj, 1.0)
    return out
