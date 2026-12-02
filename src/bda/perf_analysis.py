"""Summaries of the stage-5 benchmark tables (kept apart from benchmark.py, whose workers
re-import that module while an experiment runs)."""
from __future__ import annotations

import pandas as pd

from . import config


def fastest_table(bench: pd.DataFrame) -> pd.DataFrame:
    """Per min_sup: mean time of every algorithm, the winner and its speed-up over the runner-up."""
    ok = bench[bench["status"] == "ok"]
    piv = ok.pivot_table(index="min_sup", columns="algorithm", values="time_mean").sort_index(ascending=False)
    status = bench.pivot_table(index="min_sup", columns="algorithm", values="status", aggfunc="first").reindex(piv.index)
    out = piv.copy()
    out["fastest"] = piv.idxmin(axis=1)
    srt = piv.apply(lambda r: r.dropna().sort_values().to_numpy(), axis=1)
    out["speedup_vs_2nd"] = [s[1] / s[0] if len(s) > 1 else float("nan") for s in srt]
    out["not_ok"] = [", ".join(f"{a}:{v}" for a, v in row.items() if isinstance(v, str) and v != "ok") for _, row in status.iterrows()]
    return out


def ratio_table(bench: pd.DataFrame, base: str = "eclat") -> pd.DataFrame:
    ok = bench[bench["status"] == "ok"]
    piv = ok.pivot_table(index="min_sup", columns="algorithm", values="time_mean").sort_index(ascending=False)
    return piv.div(piv[base], axis=0)


def per_itemset_cost(bench: pd.DataFrame) -> pd.DataFrame:
    ok = bench[bench["status"] == "ok"].copy()
    ok["us_per_itemset"] = ok["time_mean"] / ok["n_itemsets"].clip(lower=1) * 1e6
    ok["kb_per_itemset"] = ok["rss_delta_mb_mean"] * 1024 / ok["n_itemsets"].clip(lower=1)
    return ok.pivot_table(index="min_sup", columns="algorithm", values=["us_per_itemset", "kb_per_itemset"]).sort_index(ascending=False)


def consistency(bench: pd.DataFrame) -> pd.DataFrame:
    """All algorithms must report the same number of itemsets for a given min_sup."""
    ok = bench[bench["status"] == "ok"]
    g = ok.groupby("min_sup")["n_itemsets"].agg(["min", "max", "nunique"])
    g["consistent"] = g["nunique"] == 1
    return g


def structure_stats(min_sups: tuple[float, ...] = (0.05, 0.02, 0.01, 0.005, 0.003)) -> pd.DataFrame:
    """Explanatory statistics: Apriori candidates vs frequent per level, FP-tree compression,
    and average tidset density – the quantities that drive each algorithm's cost."""
    import pickle

    from .fim.apriori import generate_candidates
    from .fim.common import min_count_for, tidset_bitsets
    from .fim.fpgrowth import build_tree

    with (config.DATA_PROC / "baskets.pkl").open("rb") as f:
        baskets = pickle.load(f)["baskets"]
    n = len(baskets)
    occurrences = sum(len(b) for b in baskets)
    bits = tidset_bitsets(baskets)
    rows = []
    for ms in min_sups:
        mc = min_count_for(ms, n)
        singles = {i: b for i, b in bits.items() if b.bit_count() >= mc}
        level: dict[tuple[int, ...], int] = {(i,): b for i, b in singles.items()}
        cands_total, freq_total, k = 0, len(level), 1
        per_level = []
        while level:
            cands = generate_candidates(list(level), set(level))
            nxt: dict[tuple[int, ...], int] = {}
            for c in cands:
                tb = level[c[:-1]] & singles[c[-1]]
                if tb.bit_count() >= mc:
                    nxt[c] = tb
            per_level.append(f"C{k + 1}={len(cands)}/F{k + 1}={len(nxt)}")
            cands_total += len(cands)
            freq_total += len(nxt)
            level = nxt
            k += 1
        tree, _ = build_tree(baskets, ms)
        kept = sum(sum(1 for i in set(b) if i in singles) for b in baskets)
        dens = sum(b.bit_count() for b in singles.values()) / (len(singles) * n) if singles else 0.0
        rows.append(
            {
                "min_sup": ms,
                "frequent_items": len(singles),
                "apriori_candidates_k_ge_2": cands_total,
                "frequent_k_ge_2": freq_total - len(singles),
                "candidate_precision": (freq_total - len(singles)) / cands_total if cands_total else float("nan"),
                "levels": " ".join(per_level),
                "fptree_nodes": tree.n_nodes,
                "filtered_item_occurrences": kept,
                "fptree_compression": kept / tree.n_nodes if tree.n_nodes else float("nan"),
                "mean_tidset_density": dens,
                "all_item_occurrences": occurrences,
            }
        )
    out = pd.DataFrame(rows)
    out.to_csv(config.RESULTS / "benchmark_structure.csv", index=False)
    return out


def main() -> None:
    R = config.RESULTS
    bench = pd.read_csv(R / "benchmark.csv")
    fastest_table(bench).to_csv(R / "benchmark_fastest.csv")
    ratio_table(bench).to_csv(R / "benchmark_ratio_vs_eclat.csv")
    per_itemset_cost(bench).to_csv(R / "benchmark_per_itemset_cost.csv")
    consistency(bench).to_csv(R / "benchmark_consistency.csv")
    structure_stats()
    for f in ("benchmark_fastest", "benchmark_ratio_vs_eclat", "benchmark_consistency"):
        print(f"== {f}")
        print(pd.read_csv(R / f"{f}.csv").round(3).to_string(index=False))


if __name__ == "__main__":
    main()
