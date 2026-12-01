"""RFM customer segmentation (quintile scores + named segments, and k-means for comparison)."""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler

from . import config


def rfm_table(df: pd.DataFrame, snapshot: pd.Timestamp | None = None) -> pd.DataFrame:
    d = df.dropna(subset=["CustomerID"]).assign(amount=lambda x: x["Quantity"] * x["UnitPrice"])
    snap = snapshot if snapshot is not None else d["InvoiceDate"].max().normalize() + pd.Timedelta(days=1)
    g = d.groupby("CustomerID")
    out = pd.DataFrame(
        {
            "recency_days": (snap - g["InvoiceDate"].max()).dt.days,
            "frequency": g["InvoiceNo"].nunique(),
            "monetary": g["amount"].sum(),
        }
    )
    return out


def quintile_score(s: pd.Series, higher_is_better: bool = True) -> pd.Series:
    """1..5 scores using ranks (ties broken by order) so quintiles are balanced."""
    r = s.rank(method="first", ascending=higher_is_better)
    return pd.qcut(r, 5, labels=[1, 2, 3, 4, 5]).astype(int)


SEGMENT_ORDER: tuple[str, ...] = ("Champions", "Loyal", "Potential", "At risk", "Hibernating")


def name_segment(r: int, f: int, m: int) -> str:
    fm = (f + m) / 2
    if r >= 4 and fm >= 4:
        return "Champions"
    if r >= 3 and fm >= 3:
        return "Loyal"
    if r >= 4 and fm < 3:
        return "Potential"
    if r <= 2 and fm >= 3:
        return "At risk"
    return "Hibernating"


def score(rfm: pd.DataFrame) -> pd.DataFrame:
    out = rfm.copy()
    out["R"] = quintile_score(out["recency_days"], higher_is_better=False)
    out["F"] = quintile_score(out["frequency"])
    out["M"] = quintile_score(out["monetary"])
    out["segment"] = [name_segment(r, f, m) for r, f, m in zip(out["R"], out["F"], out["M"], strict=True)]
    return out


def kmeans_segments(rfm: pd.DataFrame, ks: range = range(2, 9), seed: int = config.SEED) -> tuple[pd.Series, pd.DataFrame]:
    x = np.column_stack([np.log1p(rfm["recency_days"]), np.log1p(rfm["frequency"]), np.log1p(rfm["monetary"].clip(lower=0))])
    xs = StandardScaler().fit_transform(x)
    rows = []
    best_k, best_s, best_lab = 0, -1.0, None
    for k in ks:
        km = KMeans(n_clusters=k, n_init=10, random_state=seed).fit(xs)
        s = silhouette_score(xs, km.labels_, sample_size=min(3000, len(xs)), random_state=seed)
        rows.append({"k": k, "inertia": km.inertia_, "silhouette": s})
        if s > best_s:
            best_k, best_s, best_lab = k, s, km.labels_
    assert best_lab is not None
    return pd.Series(best_lab, index=rfm.index, name=f"kmeans_k{best_k}"), pd.DataFrame(rows)
