"""Stage 4 pipeline: segment comparison, temporal stability, recommender evaluation, RFM."""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import config, plotting, recommend, rfm, segments, stability
from .plotting import plt
from .transactions import item_descriptions

MIN_SUP: float = 0.01
MIN_CONF: float = 0.5
CUTOFF: str = "2011-09-01"  # first 9 months (Dec-2010..Aug-2011) train, last 4 (Sep..Dec-2011) test
KS: tuple[int, ...] = (1, 3, 5, 10)
REC_MAX_LEN: int = 3  # rules with up to 2 antecedent items for the recommender (D19)
MONTHLY_SUP: float = 0.02  # per-month mining threshold (D19)
MONTHLY_MAX_LEN: int = 3
HOLDOUT_MAX_LEN: int = 4


def segment_comparison(df: pd.DataFrame, desc: dict[str, str]) -> None:
    R = config.RESULTS
    uk = df[df["Country"] == "United Kingdom"]
    ov = df[df["Country"] != "United Kingdom"]
    month = df["InvoiceDate"].dt.month
    fest = df[month.isin(config.FESTIVE_MONTHS)]
    norm = df[~month.isin(config.FESTIVE_MONTHS)]
    pairs = {"uk_vs_overseas": (uk, "UK", ov, "Overseas"), "normal_vs_festive": (norm, "Normal months", fest, "Festive (Sep-Nov)")}
    comp_rows = []
    for key, (da, na, db, nb) in pairs.items():
        for ms in (0.02, MIN_SUP):
            a = segments.mine_segment(da, na, ms, MIN_CONF, desc)
            b = segments.mine_segment(db, nb, ms, MIN_CONF, desc)
            row = segments.compare_pair(a, b)
            row.update(comparison=key, min_sup=ms)
            comp_rows.append(row)
            if ms != MIN_SUP:
                continue
            ua = segments.unique_rules_with_test(a, db)
            ub = segments.unique_rules_with_test(b, da)
            for tag, u, other in ((na, ua, b), (nb, ub, a)):
                only = u[~u.set_index(["antecedent_codes", "consequent_codes"]).index.isin(list(other.keys))]
                only = only.sort_values("lift", ascending=False)
                only.to_csv(R / f"segments_{key}_only_{tag.split()[0].lower()}.csv", index=False)
            # distinctive items: support ratio between segments
            sup = pd.DataFrame({na: a.item_support, nb: b.item_support}).fillna(0)
            sup["ratio_a_over_b"] = (sup[na] + 1e-4) / (sup[nb] + 1e-4)
            sup["description"] = sup.index.map(lambda c: desc.get(c, c))
            sup[(sup[na] >= 0.01) | (sup[nb] >= 0.01)].sort_values("ratio_a_over_b").to_csv(R / f"segments_{key}_item_support.csv")
    pd.DataFrame(comp_rows).to_csv(R / "segments_comparison.csv", index=False)


def temporal(df: pd.DataFrame, desc: dict[str, str]) -> None:
    R = config.RESULTS
    train, test = stability.split_by_date(df, CUTOFF)
    rows = []
    for ms in (0.02, MIN_SUP):
        val, summ = stability.holdout_validation(train, test, ms, MIN_CONF, desc, max_len=HOLDOUT_MAX_LEN)
        summ["min_sup"] = ms
        rows.append(summ)
        if ms == MIN_SUP:
            val.to_csv(R / "stability_holdout_rules.csv", index=False)
            fig, ax = plt.subplots(figsize=(5.5, 5))
            ax.scatter(val["confidence_train"], val["confidence_test"], s=10, alpha=0.6, c=np.where(val["both_hold"], plotting.PALETTE[2], plotting.PALETTE[3]))
            ax.plot([0.5, 1], [0.5, 1], "k:", lw=1)
            ax.axhline(MIN_CONF, color="grey", ls="--", lw=0.8)
            ax.set_xlabel("confidence, train (Dec-10..Aug-11)")
            ax.set_ylabel("confidence, test (Sep-11..Dec-11)")
            ax.set_title(f"Hold-out stability: {summ['both_hold']:.0%} of rules keep sup & conf")
            plotting.save(fig, "stability_holdout.png")
    pd.DataFrame(rows).to_csv(R / "stability_holdout_summary.csv", index=False)

    # Monthly mining: invoices above the global 99th percentile of basket size are excluded
    # (D19). In January 2011, 21 such invoices (mostly without CustomerID) make up 2% of the
    # month by themselves and generate >250k spurious rules; the raw run is kept for reference.
    sizes = df.groupby("InvoiceNo")["StockCode"].nunique()
    cap = float(sizes.quantile(0.99))
    df_trim = df[df["InvoiceNo"].map(sizes) <= cap]
    raw = stability.monthly_rules(df, MONTHLY_SUP, MIN_CONF, max_len=MONTHLY_MAX_LEN)
    pd.DataFrame({"month": list(raw), "rules": [len(v) for v in raw.values()], "giant_invoices": [int(((df_m := df[df["InvoiceDate"].dt.to_period("M").astype(str) == m]).groupby("InvoiceNo")["StockCode"].nunique() > cap).sum()) for m in raw]}).to_csv(R / "stability_monthly_summary_raw.csv", index=False)
    monthly = stability.monthly_rules(df_trim, MONTHLY_SUP, MIN_CONF, max_len=MONTHLY_MAX_LEN)
    months = list(monthly)
    jac = pd.DataFrame([[segments.jaccard(monthly[a], monthly[b]) for b in months] for a in months], index=months, columns=months)
    jac.to_csv(R / "stability_monthly_jaccard.csv")
    from .rules import generate
    from .rules_pipeline import load as load_global

    st, _ = load_global()
    gkeys = segments.mine_segment(df_trim, "global_trimmed", MONTHLY_SUP, MIN_CONF, max_len=MONTHLY_MAX_LEN).keys
    summ_m = pd.DataFrame({"month": months, "rules": [len(monthly[m]) for m in months], "jaccard_with_global": [segments.jaccard(monthly[m], gkeys) for m in months], "share_of_global_found": [len(monthly[m] & gkeys) / len(gkeys) for m in months]})
    summ_m["basket_cap"] = cap
    summ_m.to_csv(R / "stability_monthly_summary.csv", index=False)
    # rules found in how many months
    from collections import Counter

    freq = Counter(k for m in months for k in monthly[m])
    persist = pd.Series(freq).value_counts().sort_index()
    persist.rename_axis("months_present").rename("rules").to_csv(R / "stability_rule_persistence.csv")
    # track top global rules (pairs, by support) month by month
    g1 = generate(st["itemsets"][MIN_SUP], st["n"], MIN_CONF, st["items"])
    top = g1[g1["length"] == 2].nlargest(12, "support")
    keys = list(zip(top["antecedent_codes"], top["consequent_codes"], strict=True))
    tr = stability.monthly_tracking(df, keys)
    tr["rule"] = tr["antecedent_codes"].map(lambda t: desc.get(t[0], t[0])[:28]) + " → " + tr["consequent_codes"].map(lambda t: desc.get(t[0], t[0])[:28])
    piv = tr.pivot_table(index="rule", columns="month", values="confidence")
    piv.to_csv(R / "stability_monthly_confidence_top12.csv")

    fig, axes = plt.subplots(1, 3, figsize=(18, 5.2), gridspec_kw={"width_ratios": [1.1, 1, 1.4]})
    ax = axes[0]
    ax.bar(summ_m["month"], summ_m["rules"], color=plotting.PALETTE[0])
    ax.set_ylabel("rules mined in month")
    ax2 = ax.twinx()
    ax2.plot(summ_m["month"], summ_m["jaccard_with_global"], color=plotting.PALETTE[1], marker="o")
    ax2.set_ylabel("Jaccard with global rule set")
    ax2.grid(False)
    ax.tick_params(axis="x", rotation=60)
    ax.set_title(f"Monthly rule mining (min_sup={MONTHLY_SUP:.0%}, conf≥{MIN_CONF}, len≤{MONTHLY_MAX_LEN})")
    im = axes[1].imshow(jac.values, cmap="viridis", vmin=0, vmax=1)
    axes[1].set_xticks(range(len(months)), months, rotation=60, fontsize=7)
    axes[1].set_yticks(range(len(months)), months, fontsize=7)
    axes[1].grid(False)
    axes[1].set_title("Month-to-month Jaccard of rule sets")
    fig.colorbar(im, ax=axes[1], fraction=0.046)
    im2 = axes[2].imshow(piv.values, cmap="magma", vmin=0, vmax=1, aspect="auto")
    axes[2].set_xticks(range(piv.shape[1]), piv.columns, rotation=60, fontsize=7)
    axes[2].set_yticks(range(piv.shape[0]), piv.index, fontsize=6.5)
    axes[2].grid(False)
    axes[2].set_title("Monthly confidence of the 12 most frequent pair rules")
    fig.colorbar(im2, ax=axes[2], fraction=0.046, label="confidence")
    plotting.save(fig, "stability_monthly.png")


def recommender_eval(df: pd.DataFrame) -> None:
    R = config.RESULTS
    train, test = stability.split_by_date(df, CUTOFF)
    test_baskets = list(test.groupby("InvoiceNo")["StockCode"].agg(frozenset))
    train_baskets = list(train.groupby("InvoiceNo")["StockCode"].agg(frozenset))
    pop = list(train.groupby("StockCode")["InvoiceNo"].nunique().sort_values(ascending=False).index)
    cases = recommend.loo_cases(test_baskets, seed=config.SEED)
    models: dict[str, object] = {"popularity": recommend.PopularityRecommender(pop), "item_cooccurrence": recommend.CooccurrenceRecommender(train_baskets)}
    for ms in (MIN_SUP, 0.005, 0.003):
        seg = segments.mine_segment(train, "train", ms, 0.1, max_len=REC_MAX_LEN)
        for sc in ("confidence", "lift", "kulczynski"):
            models[f"rules_{ms:g}_{sc}"] = recommend.RuleRecommender(seg.rules, sc, pop, backfill=False)
            models[f"rules_{ms:g}_{sc}+pop"] = recommend.RuleRecommender(seg.rules, sc, pop, backfill=True)
    rows: list[dict[str, object]] = []
    hits: dict[str, np.ndarray] = {}
    for name, m in models.items():
        met, h = recommend.evaluate(m, cases, KS)
        hits[name] = h
        lo, hi = recommend.bootstrap_ci(h[:, KS.index(10)].astype(float))
        rows.append({"model": name, **met, "hit@10_ci_low": lo, "hit@10_ci_high": hi})
    res = pd.DataFrame(rows).set_index("model")
    # paired McNemar vs popularity at K=10
    j = KS.index(10)
    for name in res.index:
        a_only, b_only, p = recommend.mcnemar(hits[name][:, j], hits["popularity"][:, j])
        res.loc[name, "wins_vs_pop@10"] = a_only
        res.loc[name, "losses_vs_pop@10"] = b_only
        res.loc[name, "mcnemar_p@10"] = p
    res.to_csv(R / "recommend_results.csv")
    best = res.drop(index=["popularity"]).sort_values("hit@10", ascending=False).head(5).index.tolist()
    show = ["popularity", "item_cooccurrence", *[b for b in best if b != "item_cooccurrence"]][:6]
    fig, axes = plt.subplots(1, 2, figsize=(12, 4))
    for name in show:
        axes[0].plot(KS, [res.loc[name, f"hit@{k}"] for k in KS], marker="o", label=name)
        axes[1].plot(KS, [res.loc[name, f"precision@{k}"] for k in KS], marker="o", label=name)
    axes[0].set_xlabel("K")
    axes[0].set_ylabel("hit rate@K")
    axes[1].set_xlabel("K")
    axes[1].set_ylabel("precision@K")
    axes[0].set_title(f"Leave-one-out on {len(cases)} test baskets (Sep-Dec 2011)")
    axes[1].legend(fontsize=7)
    plotting.save(fig, "recommend_hit_precision.png")


def rfm_analysis(df: pd.DataFrame, desc: dict[str, str]) -> None:
    R = config.RESULTS
    t = rfm.score(rfm.rfm_table(df))
    km, km_scores = rfm.kmeans_segments(t)
    t[km.name] = km
    km_scores.to_csv(R / "rfm_kmeans_selection.csv", index=False)
    t.to_csv(R / "rfm_customers.csv")
    prof = t.groupby("segment").agg(customers=("R", "size"), recency_median=("recency_days", "median"), frequency_median=("frequency", "median"), monetary_median=("monetary", "median"), monetary_total=("monetary", "sum"))
    prof["revenue_share"] = prof["monetary_total"] / prof["monetary_total"].sum()
    prof = prof.reindex([s for s in rfm.SEGMENT_ORDER if s in prof.index])
    ct = pd.crosstab(t["segment"], t[km.name])
    ct.to_csv(R / "rfm_segment_vs_kmeans.csv")
    seg_of = t["segment"]
    d = df.dropna(subset=["CustomerID"]).assign(segment=lambda x: x["CustomerID"].map(seg_of))
    basket = d.groupby(["segment", "InvoiceNo"])["StockCode"].nunique().groupby(level=0).agg(["mean", "median"])
    prof = prof.join(basket.rename(columns={"mean": "basket_mean", "median": "basket_median"}))
    rules_rows, item_rows = [], []
    seg_rules = {}
    overall_sup = d.groupby("StockCode")["InvoiceNo"].nunique() / d["InvoiceNo"].nunique()
    for s in prof.index:
        sub = d[d["segment"] == s]
        sr = segments.mine_segment(sub, s, 0.02, MIN_CONF, desc)
        seg_rules[s] = sr
        top = sr.rules.nlargest(5, "lift")
        for row in top.itertuples():
            rules_rows.append({"segment": s, "rule": row.rule_text, "support": row.support, "confidence": row.confidence, "lift": row.lift})
        # distinctive items: support in segment relative to all customers
        lift_item = (sr.item_support / overall_sup.reindex(sr.item_support.index)).where(sr.item_support >= 0.02).dropna().sort_values(ascending=False).head(8)
        for code, v in lift_item.items():
            item_rows.append({"segment": s, "item": desc.get(code, code), "support_in_segment": sr.item_support[code], "support_all": overall_sup[code], "ratio": v})
        prof.loc[s, "rules_at_2pct"] = len(sr.keys)
    names = list(seg_rules)
    jac = pd.DataFrame([[segments.jaccard(seg_rules[a].keys, seg_rules[b].keys) for b in names] for a in names], index=names, columns=names)
    jac.to_csv(R / "rfm_rules_jaccard.csv")
    prof.to_csv(R / "rfm_profile.csv")
    pd.DataFrame(rules_rows).to_csv(R / "rfm_top_rules.csv", index=False)
    pd.DataFrame(item_rows).to_csv(R / "rfm_distinctive_items.csv", index=False)
    fig, axes = plt.subplots(1, 3, figsize=(15, 4))
    axes[0].bar(prof.index, prof["customers"], color=plotting.PALETTE[0])
    axes[0].set_title("Customers per RFM segment")
    axes[0].tick_params(axis="x", rotation=30)
    axes[1].bar(prof.index, prof["revenue_share"], color=plotting.PALETTE[1])
    axes[1].set_title("Revenue share")
    axes[1].tick_params(axis="x", rotation=30)
    axes[2].bar(prof.index, prof["basket_median"], color=plotting.PALETTE[2])
    axes[2].set_title("Median basket size (distinct items)")
    axes[2].tick_params(axis="x", rotation=30)
    plotting.save(fig, "rfm_segments.png")


def run() -> None:
    plotting.setup()
    df = pd.read_pickle(config.CLEAN_CACHE)
    desc = item_descriptions(df)
    segment_comparison(df, desc)
    temporal(df, desc)
    recommender_eval(df)
    rfm_analysis(df, desc)


def main() -> None:
    run()
    for f in ("segments_comparison", "stability_holdout_summary", "stability_monthly_summary", "recommend_results", "rfm_profile"):
        print(f"== {f}")
        print(pd.read_csv(config.RESULTS / f"{f}.csv").to_string(index=False))


if __name__ == "__main__":
    main()
