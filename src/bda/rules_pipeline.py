"""Stage 3 pipeline: rules, interestingness measures, multiple testing, ranking comparison,
case studies, null-invariance experiment and visualisations."""
from __future__ import annotations

import pickle
from itertools import combinations

import networkx as nx
import numpy as np
import pandas as pd
from scipy import stats

from . import config, measures, plotting
from .fim import fpgrowth
from .plotting import plt
from .rules import describe, generate, rule_keys
from .transactions import build, item_descriptions

MAIN_SUP: float = 0.01
MAIN_CONF: float = 0.5
CONFS: tuple[float, ...] = (0.3, 0.5, 0.7)
ALPHA: float = 0.05
TOP_K: int = 20
RANK_MEASURES: tuple[str, ...] = (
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
NULL_FACTORS: tuple[float, ...] = (0, 0.5, 1, 2, 5, 10, 20, 50, 100)


def load() -> tuple[dict, dict[str, str]]:
    with (config.DATA_PROC / "itemsets.pkl").open("rb") as f:
        st = pickle.load(f)
    desc = item_descriptions(pd.read_pickle(config.CLEAN_CACHE))
    return st, desc


def sensitivity(st: dict) -> pd.DataFrame:
    rows = []
    for ms, its in st["itemsets"].items():
        for c in CONFS:
            r = generate(its, st["n"], c, st["items"])
            row = {"min_sup": ms, "min_conf": c, "rules": len(r)}
            if len(r):
                row.update(
                    lift_median=float(r["lift"].median()),
                    lift_min=float(r["lift"].min()),
                    kulc_median=float(r["kulczynski"].median()),
                    share_ir_gt_0_5=float((r["imbalance_ratio"] > 0.5).mean()),
                    max_length=int(r["length"].max()),
                    distinct_items=len({i for t in r["antecedent"] for i in t} | {i for t in r["consequent"] for i in t}),
                )
            rows.append(row)
    out = pd.DataFrame(rows)
    out.to_csv(config.RESULTS / "rules_sensitivity.csv", index=False)
    # lift distribution per confidence threshold at MAIN_SUP
    fig, ax = plt.subplots(figsize=(6, 3.6))
    its = st["itemsets"][MAIN_SUP]
    for c in CONFS:
        r = generate(its, st["n"], c, st["items"])
        ax.hist(np.log2(r["lift"]), bins=40, alpha=0.5, label=f"conf ≥ {c} (n={len(r)})")
    ax.set_xlabel("log2(lift)")
    ax.set_ylabel("rules")
    ax.set_title(f"Lift distribution by confidence threshold (min_sup={MAIN_SUP:.0%})")
    ax.legend()
    plotting.save(fig, "rules_conf_sensitivity.png")
    return out


def add_tests(r: pd.DataFrame, m_hypotheses: int) -> pd.DataFrame:
    r = r.copy()
    r["p_bonferroni"] = measures.bonferroni(r["chi2_p"], m_hypotheses)
    r["p_bh"] = measures.benjamini_hochberg(r["chi2_p"], m_hypotheses)
    r["sig_raw"] = r["chi2_p"] < ALPHA
    r["sig_bonferroni"] = r["p_bonferroni"] < ALPHA
    r["sig_bh"] = r["p_bh"] < ALPHA
    r["positive"] = r["lift"] > 1
    return r


def ranking_comparison(r: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    ms = list(RANK_MEASURES)
    vals = r[ms].replace(np.inf, np.nan)
    # conviction = inf when confidence = 1: rank them highest
    vals["conviction"] = vals["conviction"].fillna(vals["conviction"].max() * 10 if vals["conviction"].notna().any() else 1e9)
    tau = pd.DataFrame(index=ms, columns=ms, dtype=float)
    overlap = pd.DataFrame(index=ms, columns=ms, dtype=float)
    tops = {m: set(vals[m].nlargest(TOP_K, keep="first").index) for m in ms}
    for a in ms:
        for b in ms:
            tau.loc[a, b] = stats.kendalltau(vals[a], vals[b]).statistic
            overlap.loc[a, b] = len(tops[a] & tops[b]) / TOP_K
    top_table = pd.DataFrame({m: list(vals[m].nlargest(TOP_K, keep="first").index) for m in ms})
    return tau, overlap, top_table


def heatmaps(tau: pd.DataFrame, overlap: pd.DataFrame) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(13, 5.5))
    for ax, mat, title, cmap, vmin in ((axes[0], tau, "Kendall τ-b between rankings (all rules)", "RdBu_r", -1), (axes[1], overlap, f"Top-{TOP_K} overlap rate", "Blues", 0)):
        im = ax.imshow(mat.values.astype(float), cmap=cmap, vmin=vmin, vmax=1)
        ax.set_xticks(range(len(mat)), mat.columns, rotation=60, ha="right")
        ax.set_yticks(range(len(mat)), mat.index)
        ax.grid(False)
        for i in range(len(mat)):
            for j in range(len(mat)):
                v = float(mat.iloc[i, j])
                ax.text(j, i, f"{v:.2f}", ha="center", va="center", fontsize=6.5, color="white" if abs(v) > 0.6 else "black")
        ax.set_title(title)
        fig.colorbar(im, ax=ax, fraction=0.046)
    plotting.save(fig, "rules_ranking_heatmap.png")


def case_studies(r: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Strong-but-uninteresting rules and highly imbalanced rules (5 each)."""
    strong = r[(r["support"] >= r["support"].quantile(0.75)) & (r["confidence"] >= 0.6)].copy()
    # closeness to "no correlation" under two views: lift near 1, Kulczynski near 0.5
    strong["uninteresting_score"] = np.minimum(np.abs(np.log(strong["lift"])) / np.log(r["lift"]).abs().max(), np.abs(strong["kulczynski"] - 0.5) / 0.5)
    # one rule per consequent so the five cases are not five variants of the same pattern
    su = strong.sort_values("uninteresting_score").drop_duplicates(subset=["consequent_codes"]).head(5)
    imb = r.sort_values("imbalance_ratio", ascending=False).drop_duplicates(subset=["consequent_codes"]).head(5)
    return su, imb


def null_experiment(r: pd.DataFrame, n: int) -> pd.DataFrame:
    """Add k*n empty transactions: only N changes; recompute all measures."""
    pick = pd.concat(
        [
            r.nlargest(1, "lift"),
            r.nlargest(1, "support"),
            r.loc[[r["kulczynski"].sub(0.5).abs().idxmin()]],
            r.nlargest(1, "imbalance_ratio"),
        ]
    ).drop_duplicates(subset=["n_ab", "n_a", "n_b"])
    rows = []
    for rid, row in enumerate(pick.itertuples()):
        for k in NULL_FACTORS:
            N = n + int(round(k * n))
            m = measures.compute(row.n_ab, row.n_a, row.n_b, N).iloc[0].to_dict()
            rows.append({"rule_id": rid, "rule": row.rule_text, "null_factor": k, "N": N, **m})
    return pd.DataFrame(rows)


def null_plot(ne: pd.DataFrame) -> None:
    show = ["lift", "chi2", "leverage", "conviction", "kulczynski", "cosine", "all_confidence", "max_confidence", "imbalance_ratio", "jaccard"]
    fig, axes = plt.subplots(2, 5, figsize=(16, 6), sharex=True)
    for ax, m in zip(axes.ravel(), show, strict=True):
        for rid, g in ne.groupby("rule_id"):
            base = g[m].iloc[0]
            ax.plot(g["null_factor"] + 1, g[m] / base if base not in (0, np.inf) else g[m], marker="o", ms=3, label=f"rule {rid}")
        ax.set_xscale("log")
        inv = m in measures.NULL_INVARIANT
        ax.set_title(f"{m}\n({'null-invariant' if inv else 'NOT null-invariant'})", color="green" if inv else "crimson", fontsize=9)
        ax.set_ylabel("value / value at k=0", fontsize=8)
    for ax in axes[1]:
        ax.set_xlabel("1 + k  (k·N null transactions added)")
    axes[0, 0].legend(fontsize=7)
    fig.suptitle("Null-transaction experiment: relative change of each measure")
    plotting.save(fig, "rules_null_invariance.png")


def scatter_plot(r: pd.DataFrame) -> None:
    fig, ax = plt.subplots(figsize=(7, 4.5))
    sc = ax.scatter(r["support"], r["confidence"], c=np.log2(r["lift"]), s=10 + 40 * (r["length"] - 2), cmap="viridis", alpha=0.75, edgecolors="none")
    ax.set_xscale("log")
    ax.set_xlabel("support (log)")
    ax.set_ylabel("confidence")
    fig.colorbar(sc, ax=ax, label="log2(lift)")
    ax.set_title(f"Rules at min_sup={MAIN_SUP:.0%}, conf≥{MAIN_CONF} (marker size = rule length)")
    plotting.save(fig, "rules_support_confidence.png")


def network_plot(r: pd.DataFrame, desc: dict[str, str], top: int = 80) -> None:
    pairs = r[(r["length"] == 2)].nlargest(top, "lift")
    g = nx.DiGraph()
    for row in pairs.itertuples():
        a, b = row.antecedent_codes[0], row.consequent_codes[0]
        g.add_edge(a, b, lift=row.lift, conf=row.confidence)
    deg = dict(g.degree())
    pos = nx.spring_layout(g, seed=config.SEED, k=0.9)
    fig, ax = plt.subplots(figsize=(13, 10))
    lifts = np.array([d["lift"] for _, _, d in g.edges(data=True)])
    nx.draw_networkx_edges(g, pos, ax=ax, edge_color=lifts, edge_cmap=plt.cm.plasma, width=1.2 + 2 * (lifts - lifts.min()) / (np.ptp(lifts) + 1e-9), arrows=True, arrowsize=10, connectionstyle="arc3,rad=0.08")
    nx.draw_networkx_nodes(g, pos, ax=ax, node_size=[120 + 60 * deg[n] for n in g.nodes], node_color="#93c5fd", edgecolors="#1e3a8a")
    nx.draw_networkx_labels(g, pos, ax=ax, labels={n: desc.get(n, n)[:32].title() for n in g.nodes}, font_size=7)
    ax.set_title(f"Top-{top} pairwise rules by lift (edge colour = lift); communities = product families")
    ax.axis("off")
    plotting.save(fig, "rules_network.png")
    comps = sorted(nx.connected_components(g.to_undirected()), key=len, reverse=True)
    rows = [{"component": i, "size": len(c), "items": " | ".join(sorted(desc.get(n, n) for n in c))} for i, c in enumerate(comps)]
    pd.DataFrame(rows).to_csv(config.RESULTS / "rules_network_components.csv", index=False)


def correlation_plot(r: pd.DataFrame) -> pd.DataFrame:
    ms = list(RANK_MEASURES)
    vals = r[ms].replace(np.inf, np.nan)
    corr = vals.corr(method="spearman")
    corr.to_csv(config.RESULTS / "rules_measure_correlation.csv")
    fig, ax = plt.subplots(figsize=(7.5, 6.5))
    im = ax.imshow(corr.values, cmap="RdBu_r", vmin=-1, vmax=1)
    ax.set_xticks(range(len(ms)), ms, rotation=60, ha="right")
    ax.set_yticks(range(len(ms)), ms)
    ax.grid(False)
    for i in range(len(ms)):
        for j in range(len(ms)):
            ax.text(j, i, f"{corr.values[i, j]:.2f}", ha="center", va="center", fontsize=6.5, color="white" if abs(corr.values[i, j]) > 0.6 else "black")
    fig.colorbar(im, ax=ax, fraction=0.046)
    ax.set_title("Spearman correlation between measures (all rules)")
    plotting.save(fig, "rules_measure_correlation.png")
    return corr


def case_normalisation_sensitivity(base: pd.DataFrame) -> dict[str, float]:
    """Re-mine with upper-cased StockCodes (see decisions D4) and compare rule sets."""
    df = pd.read_pickle(config.CLEAN_CACHE)
    df = df.assign(StockCode=df["StockCode"].str.upper())
    td = build(df)
    its = fpgrowth(td.baskets, MAIN_SUP)
    r2 = generate(its, td.n_transactions, MAIN_CONF, td.items)
    k1 = {(tuple(c.upper() for c in a), tuple(c.upper() for c in b)) for a, b in rule_keys(base)}
    k2 = rule_keys(r2)
    out = {"rules_original": len(k1), "rules_uppercase": len(k2), "common": len(k1 & k2), "only_original": len(k1 - k2), "only_uppercase": len(k2 - k1), "jaccard": len(k1 & k2) / len(k1 | k2), "items_uppercase": td.n_items}
    pd.Series(out).to_csv(config.RESULTS / "rules_case_sensitivity.csv", header=["value"])
    return out


def significance_grid(st: dict) -> pd.DataFrame:
    """How many rules survive correction when no confidence filter hides weak/negative ones."""
    rows = []
    for ms in sorted(st["itemsets"]):
        its = st["itemsets"][ms]
        if len(its) < 2 or max(len(k) for k in its) < 2:
            continue
        allr = generate(its, st["n"], 0.0, st["items"])
        m = len(allr)
        for c in (0.0, *CONFS):
            sub = allr[allr["confidence"] >= c]
            p = sub["chi2_p"].to_numpy()
            rows.append(
                {
                    "min_sup": ms,
                    "min_conf": c,
                    "rules": len(sub),
                    "m_hypotheses": m,
                    "sig_raw": int((p < ALPHA).sum()),
                    "sig_bonferroni": int((measures.bonferroni(p, m) < ALPHA).sum()),
                    "sig_bh": int((measures.benjamini_hochberg(p, m) < ALPHA).sum()),
                    "negative_lift": int((sub["lift"] < 1).sum()),
                    "lift_lt_1_2": int((sub["lift"] < 1.2).sum()),
                    "max_p": float(p.max()) if len(p) else np.nan,
                }
            )
    out = pd.DataFrame(rows)
    out.to_csv(config.RESULTS / "rules_significance_grid.csv", index=False)
    return out


def run() -> None:
    plotting.setup()
    st, desc = load()
    n = st["n"]
    sensitivity(st)
    significance_grid(st)
    its = st["itemsets"][MAIN_SUP]
    r = generate(its, n, MAIN_CONF, st["items"])
    m_all = len(generate(its, n, 0.0, st["items"]))  # every rule that could be formed from frequent itemsets
    r = add_tests(r, m_all)
    r["rule_text"] = describe(r, desc)
    cols = ["rule_text", "antecedent_codes", "consequent_codes", "length", "n_ab", "n_a", "n_b", *measures.MEASURES[1:], "support", "chi2_p", "p_bonferroni", "p_bh", "sig_raw", "sig_bonferroni", "sig_bh", "positive"]
    cols = list(dict.fromkeys(cols))
    r[cols].to_csv(config.RESULTS / "rules_main.csv", index=False)
    pd.Series(
        {
            "min_sup": MAIN_SUP,
            "min_conf": MAIN_CONF,
            "rules": len(r),
            "hypotheses_m": m_all,
            "sig_raw": int(r["sig_raw"].sum()),
            "sig_bonferroni": int(r["sig_bonferroni"].sum()),
            "sig_bh": int(r["sig_bh"].sum()),
            "sig_bh_m_equals_rules": int((measures.benjamini_hochberg(r["chi2_p"]) < ALPHA).sum()),
            "negative_correlation_rules": int((~r["positive"]).sum()),
            "min_p_nonsig_bonf": float(r.loc[~r["sig_bonferroni"], "chi2_p"].min()) if (~r["sig_bonferroni"]).any() else np.nan,
        }
    ).to_csv(config.RESULTS / "rules_significance.csv", header=["value"])
    tau, overlap, top_table = ranking_comparison(r)
    tau.to_csv(config.RESULTS / "rules_kendall_tau.csv")
    overlap.to_csv(config.RESULTS / "rules_top20_overlap.csv")
    top_text = top_table.apply(lambda col: col.map(r["rule_text"]))
    top_text.to_csv(config.RESULTS / "rules_top20_by_measure.csv", index_label="rank")
    heatmaps(tau, overlap)
    su, imb = case_studies(r)
    case_cols = ["rule_text", "support", "antecedent_support", "consequent_support", "confidence", "lift", "kulczynski", "imbalance_ratio", "all_confidence", "max_confidence", "cosine", "chi2", "p_bh"]
    su[case_cols].to_csv(config.RESULTS / "rules_case_strong_uninteresting.csv", index=False)
    imb[case_cols].to_csv(config.RESULTS / "rules_case_imbalanced.csv", index=False)
    ne = null_experiment(r, n)
    ne.to_csv(config.RESULTS / "rules_null_experiment.csv", index=False)
    null_plot(ne)
    scatter_plot(r)
    network_plot(r, desc)
    correlation_plot(r)
    case_normalisation_sensitivity(r)
    _rules_at_low_support(st, desc)


def _rules_at_low_support(st: dict, desc: dict[str, str]) -> None:
    """Secondary rule set at 0.5% (used by the demo and segment analyses)."""
    ms = min(st["itemsets"])
    r = generate(st["itemsets"][ms], st["n"], MAIN_CONF, st["items"])
    r["rule_text"] = describe(r, desc)
    r.drop(columns=["antecedent", "consequent"]).to_csv(config.RESULTS / f"rules_minsup_{ms:g}.csv.gz", index=False)


def pair_iter(xs: list[str]) -> list[tuple[str, str]]:
    return list(combinations(xs, 2))


def main() -> None:
    run()
    print(pd.read_csv(config.RESULTS / "rules_significance.csv").to_string(index=False))
    print(pd.read_csv(config.RESULTS / "rules_case_sensitivity.csv").to_string(index=False))


if __name__ == "__main__":
    main()
