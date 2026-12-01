"""Step-by-step cleaning of the raw transactions with an audit trail."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import pandas as pd

from . import config


@dataclass(frozen=True)
class Step:
    name: str
    description: str
    fn: Callable[[pd.DataFrame], pd.DataFrame]


def is_non_product(codes: pd.Series) -> pd.Series:
    s = codes.astype(str)
    mask = s.isin(config.NON_PRODUCT_CODES)
    for p in config.NON_PRODUCT_PREFIXES:
        mask |= s.str.startswith(p)
    return mask


def _drop_cancellations(df: pd.DataFrame) -> pd.DataFrame:
    return df[~df["InvoiceNo"].str.upper().str.startswith("C")]


def _drop_adjustments(df: pd.DataFrame) -> pd.DataFrame:
    # Invoices starting with "A" are "Adjust bad debt" bookkeeping rows.
    return df[~df["InvoiceNo"].str.upper().str.startswith("A")]


def _drop_nonpositive_qty(df: pd.DataFrame) -> pd.DataFrame:
    return df[df["Quantity"] > 0]


def _drop_nonpositive_price(df: pd.DataFrame) -> pd.DataFrame:
    return df[df["UnitPrice"] > 0]


def _drop_non_product(df: pd.DataFrame) -> pd.DataFrame:
    return df[~is_non_product(df["StockCode"])]


def _drop_missing_description(df: pd.DataFrame) -> pd.DataFrame:
    desc = df["Description"].astype("string").str.strip()
    return df[desc.notna() & (desc != "")]


def _drop_duplicates(df: pd.DataFrame) -> pd.DataFrame:
    return df.drop_duplicates()


STEPS: tuple[Step, ...] = (
    Step("raw", "original file", lambda d: d),
    Step("cancellations", "InvoiceNo starting with 'C' (returns/cancellations)", _drop_cancellations),
    Step("adjustments", "InvoiceNo starting with 'A' (bad-debt adjustments)", _drop_adjustments),
    Step("quantity_le_0", "Quantity <= 0", _drop_nonpositive_qty),
    Step("unitprice_le_0", "UnitPrice <= 0", _drop_nonpositive_price),
    Step("non_product", "non-merchandise StockCodes (postage, fees, vouchers ...)", _drop_non_product),
    Step("missing_description", "missing/blank Description", _drop_missing_description),
    Step("duplicates", "exact duplicate rows", _drop_duplicates),
)


def summarize(df: pd.DataFrame) -> dict[str, float]:
    sizes = df.groupby("InvoiceNo")["StockCode"].nunique()
    return {
        "rows": len(df),
        "invoices": df["InvoiceNo"].nunique(),
        "items": df["StockCode"].nunique(),
        "customers": df["CustomerID"].nunique(),
        "mean_basket_distinct_items": float(sizes.mean()) if len(sizes) else 0.0,
    }


def clean(df: pd.DataFrame, steps: tuple[Step, ...] = STEPS) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Apply the cleaning steps in order; return (clean_df, step_log)."""
    log: list[dict[str, object]] = []
    cur = df
    for st in steps:
        before = len(cur)
        cur = st.fn(cur)
        row: dict[str, object] = {"step": st.name, "description": st.description, "removed_rows": before - len(cur)}
        row.update(summarize(cur))
        log.append(row)
    out = cur.copy()
    out["Description"] = out["Description"].astype(str).str.strip()
    return out.reset_index(drop=True), pd.DataFrame(log)


def main() -> None:
    from .data import load_raw

    config.ensure_dirs()
    raw = load_raw()
    cleaned, log = clean(raw)
    log.loc[0, "removed_rows"] = 0
    log.to_csv(config.RESULTS / "cleaning_steps.csv", index=False)
    cleaned.to_pickle(config.CLEAN_CACHE)
    print(log.to_string(index=False))


if __name__ == "__main__":
    main()
