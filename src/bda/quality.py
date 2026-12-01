"""Data-quality checks on the raw and cleaned data."""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import config


def missing_values(df: pd.DataFrame) -> pd.DataFrame:
    m = df.isna().sum().rename("missing").to_frame()
    m["share"] = m["missing"] / len(df)
    return m


def description_variants(df: pd.DataFrame) -> pd.DataFrame:
    """StockCodes mapped to more than one Description."""
    g = df.groupby("StockCode")["Description"].agg(["nunique", lambda s: " | ".join(sorted(set(map(str, s)))[:5])])
    g.columns = ["n_descriptions", "examples"]
    return g[g["n_descriptions"] > 1].sort_values("n_descriptions", ascending=False)


def code_variants(df: pd.DataFrame) -> pd.DataFrame:
    """Descriptions shared by more than one StockCode."""
    g = df.groupby("Description")["StockCode"].agg(["nunique", lambda s: " | ".join(sorted(set(s))[:6])])
    g.columns = ["n_codes", "codes"]
    return g[g["n_codes"] > 1].sort_values("n_codes", ascending=False)


def case_collisions(df: pd.DataFrame) -> pd.DataFrame:
    """StockCodes that differ only in letter case (e.g. 85123A vs 85123a)."""
    codes = pd.Series(df["StockCode"].unique())
    up = codes.str.upper()
    dup = up[up.duplicated(keep=False)]
    out = codes[dup.index].to_frame("StockCode")
    out["upper"] = dup.values
    return out.sort_values("upper")


def iqr_outliers(s: pd.Series, k: float = 3.0) -> pd.Series:
    q1, q3 = s.quantile([0.25, 0.75])
    iqr = q3 - q1
    return (s < q1 - k * iqr) | (s > q3 + k * iqr)


def outlier_summary(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for col in ("Quantity", "UnitPrice"):
        s = df[col]
        mask = iqr_outliers(np.log1p(s.clip(lower=0)))
        rows.append(
            {
                "column": col,
                "min": s.min(),
                "p50": s.median(),
                "p99": s.quantile(0.99),
                "max": s.max(),
                "outliers_log_iqr3": int(mask.sum()),
                "share": float(mask.mean()),
            }
        )
    bs = df.groupby("InvoiceNo")["StockCode"].nunique()
    m = iqr_outliers(np.log1p(bs))
    rows.append({"column": "basket_size", "min": bs.min(), "p50": bs.median(), "p99": bs.quantile(0.99), "max": bs.max(), "outliers_log_iqr3": int(m.sum()), "share": float(m.mean())})
    return pd.DataFrame(rows)


def price_dispersion(df: pd.DataFrame) -> pd.DataFrame:
    g = df.groupby("StockCode")["UnitPrice"].agg(["nunique", "min", "max", "median"])
    g["max_over_min"] = g["max"] / g["min"]
    return g.sort_values("max_over_min", ascending=False)


def invoice_consistency(df: pd.DataFrame) -> dict[str, int]:
    g = df.groupby("InvoiceNo")
    return {
        "invoices_multi_customer": int((g["CustomerID"].nunique() > 1).sum()),
        "invoices_multi_country": int((g["Country"].nunique() > 1).sum()),
        "invoices_multi_timestamp": int((g["InvoiceDate"].nunique() > 1).sum()),
        "invoices_repeated_item_lines": int((g["StockCode"].size() > g["StockCode"].nunique()).sum()),
        "customers_multi_country": int((df.dropna(subset=["CustomerID"]).groupby("CustomerID")["Country"].nunique() > 1).sum()),
    }


def run(raw: pd.DataFrame, clean: pd.DataFrame) -> dict[str, object]:
    R = config.RESULTS
    missing_values(raw).to_csv(R / "quality_missing_raw.csv")
    missing_values(clean).to_csv(R / "quality_missing_clean.csv")
    dv = description_variants(clean)
    dv.to_csv(R / "quality_description_variants.csv")
    cv = code_variants(clean)
    cv.to_csv(R / "quality_code_variants.csv")
    cc = case_collisions(clean)
    cc.to_csv(R / "quality_case_collisions.csv", index=False)
    outlier_summary(clean).to_csv(R / "quality_outliers.csv", index=False)
    pdisp = price_dispersion(clean)
    pdisp.head(50).to_csv(R / "quality_price_dispersion_top50.csv")
    top_qty = clean.nlargest(15, "Quantity")[["InvoiceNo", "StockCode", "Description", "Quantity", "UnitPrice", "CustomerID", "Country", "InvoiceDate"]]
    top_qty.to_csv(R / "quality_top_quantity_lines.csv", index=False)
    cons = invoice_consistency(clean)
    # Big quantity purchases that were later cancelled in the raw data
    canc = raw[raw["InvoiceNo"].str.startswith("C")]
    matched = top_qty.merge(canc[["StockCode", "CustomerID", "Quantity"]].assign(Quantity=lambda d: -d["Quantity"]), on=["StockCode", "CustomerID", "Quantity"])
    summary: dict[str, object] = {
        "codes_with_multiple_descriptions": len(dv),
        "descriptions_with_multiple_codes": len(cv),
        "case_collision_codes": len(cc),
        "items_price_ratio_gt_10": int((pdisp["max_over_min"] > 10).sum()),
        "top_quantity_lines_with_matching_cancellation": len(matched),
        **cons,
    }
    pd.Series(summary).to_csv(R / "quality_summary.csv", header=["value"])
    return summary


def main() -> None:
    from .data import load_raw

    raw = load_raw()
    clean = pd.read_pickle(config.CLEAN_CACHE)
    for k, v in run(raw, clean).items():
        print(f"{k}: {v}")


if __name__ == "__main__":
    main()
