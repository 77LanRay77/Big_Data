"""Exploratory data analysis: summary tables and figures."""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import config, plotting
from .plotting import plt


def gini(values: np.ndarray) -> float:
    """Gini coefficient of a non-negative array (0 = equal, ->1 = concentrated)."""
    v = np.sort(np.asarray(values, dtype=float))
    n = len(v)
    if n == 0 or v.sum() == 0:
        return 0.0
    cum = np.cumsum(v)
    return float((n + 1 - 2 * (cum / cum[-1]).sum()) / n)


def basket_sizes(df: pd.DataFrame) -> pd.Series:
    return df.groupby("InvoiceNo")["StockCode"].nunique()


def item_support(df: pd.DataFrame) -> pd.Series:
    n = df["InvoiceNo"].nunique()
    return (df.groupby("StockCode")["InvoiceNo"].nunique() / n).sort_values(ascending=False)


def country_table(df: pd.DataFrame) -> pd.DataFrame:
    inv = df.drop_duplicates("InvoiceNo")
    t = inv["Country"].value_counts().rename("invoices").to_frame()
    t["share"] = t["invoices"] / t["invoices"].sum()
    rev = (df["Quantity"] * df["UnitPrice"]).groupby(df["Country"]).sum()
    t["revenue"] = rev.reindex(t.index)
    return t


def monthly_table(df: pd.DataFrame) -> pd.DataFrame:
    month = df["InvoiceDate"].dt.to_period("M")
    g = df.assign(month=month, revenue=df["Quantity"] * df["UnitPrice"]).groupby("month")
    out = pd.DataFrame(
        {
            "invoices": g["InvoiceNo"].nunique(),
            "customers": g["CustomerID"].nunique(),
            "revenue": g["revenue"].sum(),
            "distinct_items": g["StockCode"].nunique(),
        }
    )
    out["mean_basket"] = df.assign(month=month).groupby(["month", "InvoiceNo"])["StockCode"].nunique().groupby(level=0).mean()
    out["partial_month"] = False
    last = df["InvoiceDate"].max()
    if last.day < 28:
        out.loc[last.to_period("M"), "partial_month"] = True
    return out


def customer_frequency(df: pd.DataFrame) -> pd.Series:
    return df.dropna(subset=["CustomerID"]).groupby("CustomerID")["InvoiceNo"].nunique()


def run(df: pd.DataFrame) -> dict[str, float]:
    plotting.setup()
    R = config.RESULTS
    stats: dict[str, float] = {}

    ct = country_table(df)
    ct.to_csv(R / "eda_countries.csv")
    fig, ax = plt.subplots(figsize=(7, 5))
    top = ct.head(15).iloc[::-1]
    ax.barh(top.index, top["invoices"])
    ax.set_xscale("log")
    ax.set_xlabel("invoices (log scale)")
    ax.set_title("Top-15 countries by number of invoices")
    plotting.save(fig, "eda_countries.png")

    mt = monthly_table(df)
    mt.to_csv(R / "eda_monthly.csv")
    fig, ax1 = plt.subplots(figsize=(8, 4))
    x = mt.index.astype(str)
    ax1.bar(x, mt["invoices"], color=plotting.PALETTE[0], alpha=0.8, label="invoices")
    ax1.set_ylabel("invoices")
    ax2 = ax1.twinx()
    ax2.plot(x, mt["revenue"] / 1e3, color=plotting.PALETTE[1], marker="o", label="revenue (k GBP)")
    ax2.set_ylabel("revenue (thousand GBP)")
    ax2.grid(False)
    ax1.tick_params(axis="x", rotation=45)
    ax1.set_title("Monthly invoices and revenue (Dec-2011 is a partial month)")
    fig.legend(loc="upper left", bbox_to_anchor=(0.08, 0.92))
    plotting.save(fig, "eda_monthly.png")

    bs = basket_sizes(df)
    bs.describe(percentiles=[0.25, 0.5, 0.75, 0.9, 0.99]).to_csv(R / "eda_basket_size_summary.csv")
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.8))
    axes[0].hist(bs.clip(upper=150), bins=75)
    axes[0].set_xlabel("distinct items per invoice (clipped at 150)")
    axes[0].set_ylabel("invoices")
    axes[0].axvline(bs.mean(), color="k", ls="--", lw=1, label=f"mean={bs.mean():.1f}")
    axes[0].axvline(bs.median(), color="r", ls=":", lw=1, label=f"median={bs.median():.0f}")
    axes[0].legend()
    vc = bs.value_counts().sort_index()
    axes[1].loglog(vc.index, vc.values, ".", ms=4)
    axes[1].set_xlabel("basket size (log)")
    axes[1].set_ylabel("invoices (log)")
    axes[1].set_title("Basket size distribution, log-log")
    plotting.save(fig, "eda_basket_size.png")

    sup = item_support(df)
    sup.rename("support").to_csv(R / "eda_item_support.csv")
    counts = sup.values * df["InvoiceNo"].nunique()
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.8))
    ranks = np.arange(1, len(sup) + 1)
    axes[0].loglog(ranks, sup.values, lw=1.5)
    for thr, c in [(0.05, "r"), (0.02, "orange"), (0.01, "g"), (0.005, "purple")]:
        k = int((sup.values >= thr).sum())
        axes[0].axhline(thr, color=c, ls="--", lw=0.8, label=f"min_sup={thr:.1%}: {k} items")
    axes[0].set_xlabel("item rank")
    axes[0].set_ylabel("support")
    axes[0].set_title("Item popularity (rank-support, log-log)")
    axes[0].legend(fontsize=8)
    cs = np.cumsum(np.sort(counts)[::-1]) / counts.sum()
    axes[1].plot(ranks / len(ranks), cs)
    axes[1].plot([0, 1], [0, 1], "k:", lw=0.8)
    axes[1].set_xlabel("share of items (most popular first)")
    axes[1].set_ylabel("share of item occurrences")
    axes[1].set_title(f"Concentration curve, Gini={gini(counts):.3f}")
    plotting.save(fig, "eda_item_popularity.png")

    cf = customer_frequency(df)
    cf.describe(percentiles=[0.5, 0.75, 0.9, 0.99]).to_csv(R / "eda_customer_frequency_summary.csv")
    fig, ax = plt.subplots(figsize=(6, 3.8))
    vc = cf.value_counts().sort_index()
    ax.loglog(vc.index, vc.values, "o", ms=3)
    ax.set_xlabel("invoices per customer (log)")
    ax.set_ylabel("customers (log)")
    ax.set_title(f"Purchase frequency per customer (n={len(cf)}, one-time={float((cf == 1).mean()):.1%})")
    plotting.save(fig, "eda_customer_frequency.png")

    # weekday x hour heatmap
    wd = df.drop_duplicates("InvoiceNo")
    pivot = pd.crosstab(wd["InvoiceDate"].dt.day_of_week, wd["InvoiceDate"].dt.hour)
    pivot.index = [["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"][i] for i in pivot.index]
    fig, ax = plt.subplots(figsize=(8, 3))
    im = ax.imshow(pivot.values, aspect="auto", cmap="Blues")
    ax.set_xticks(range(pivot.shape[1]), pivot.columns)
    ax.set_yticks(range(pivot.shape[0]), pivot.index)
    ax.set_xlabel("hour of day")
    ax.grid(False)
    fig.colorbar(im, ax=ax, label="invoices")
    ax.set_title("Invoices by weekday and hour")
    plotting.save(fig, "eda_weekday_hour.png")

    stats.update(
        invoices=float(df["InvoiceNo"].nunique()),
        items=float(df["StockCode"].nunique()),
        customers=float(df["CustomerID"].nunique()),
        countries=float(df["Country"].nunique()),
        uk_share=float(ct.loc["United Kingdom", "share"]),
        basket_mean=float(bs.mean()),
        basket_median=float(bs.median()),
        item_gini=gini(counts),
        items_sup_ge_1pct=float((sup >= 0.01).sum()),
        one_time_customer_share=float((cf == 1).mean()),
        invoices_without_customer=float(df[df["CustomerID"].isna()]["InvoiceNo"].nunique()),
        date_min=df["InvoiceDate"].min().timestamp(),
        date_max=df["InvoiceDate"].max().timestamp(),
    )
    pd.Series(stats).to_csv(R / "eda_stats.csv", header=["value"])
    return stats


def main() -> None:
    df = pd.read_pickle(config.CLEAN_CACHE)
    for k, v in run(df).items():
        print(f"{k}: {v}")


if __name__ == "__main__":
    main()
