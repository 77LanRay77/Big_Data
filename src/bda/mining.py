"""Stage 2 pipeline: mine frequent itemsets, verify against mlxtend, closed/maximal compression."""
from __future__ import annotations

import pickle
import time
from collections import Counter

import numpy as np
import pandas as pd
from mlxtend.frequent_patterns import apriori as mlx_apriori
from mlxtend.frequent_patterns import fpgrowth as mlx_fpgrowth

from . import config, plotting
from .fim import ALGORITHMS, Itemsets, eclat
from .fim.condensed import closed_itemsets, compression, maximal_itemsets
from .plotting import plt
from .transactions import TransactionData, build

MIN_SUPS: tuple[float, ...] = (0.05, 0.02, 0.01, 0.005)
# lower thresholds used only for the closed/maximal compression table (mined with Eclat;
# mlxtend equivalence is checked on MIN_SUPS only, see docs/decisions.md D11)
EXTRA_COMPRESSION_SUPS: tuple[float, ...] = (0.003, 0.002)


def load_transactions() -> tuple[pd.DataFrame, TransactionData]:
    df = pd.read_pickle(config.CLEAN_CACHE)
    return df, build(df)


def mlxtend_to_itemsets(frame: pd.DataFrame, items: list[str], n: int) -> tuple[Itemsets, float]:
    """Map mlxtend output to {sorted id tuple: count}; also return the max |support - count/n|."""
    idx = {it: k for k, it in enumerate(items)}
    out: Itemsets = {}
    max_err = 0.0
    for sup, s in zip(frame["support"], frame["itemsets"], strict=True):
        key = tuple(sorted(idx[i] for i in s))
        cnt = int(round(sup * n))
        out[key] = cnt
        max_err = max(max_err, abs(sup - cnt / n))
    return out, max_err


def compare(a: Itemsets, b: Itemsets) -> dict[str, int]:
    ka, kb = set(a), set(b)
    common = ka & kb
    return {
        "only_left": len(ka - kb),
        "only_right": len(kb - ka),
        "support_mismatch": sum(a[k] != b[k] for k in common),
    }


def run(min_sups: tuple[float, ...] = MIN_SUPS) -> pd.DataFrame:
    _, td = load_transactions()
    n = td.n_transactions
    frame = td.to_frame()
    rows: list[dict[str, object]] = []
    comp_rows: list[dict[str, object]] = []
    store: dict[float, Itemsets] = {}
    for ms in min_sups:
        res: dict[str, Itemsets] = {}
        times: dict[str, float] = {}
        for name, fn in ALGORITHMS.items():
            t0 = time.perf_counter()
            res[name] = fn(td.baskets, ms)
            times[name] = time.perf_counter() - t0
        t0 = time.perf_counter()
        res["eclat_diffset"] = eclat(td.baskets, ms, mode="diffset")
        times["eclat_diffset"] = time.perf_counter() - t0
        for name, fn in (("mlxtend_apriori", mlx_apriori), ("mlxtend_fpgrowth", mlx_fpgrowth)):
            t0 = time.perf_counter()
            kwargs = {"low_memory": True} if name == "mlxtend_apriori" else {}
            fr = fn(frame, min_support=ms, use_colnames=True, **kwargs)
            times[name] = time.perf_counter() - t0
            res[name], err = mlxtend_to_itemsets(fr, td.items, n)
            rows.append({"min_sup": ms, "check": f"{name}_float_vs_count_max_abs_err", "value": err})
        ref = res["mlxtend_fpgrowth"]
        for name, r in res.items():
            c = compare(r, ref)
            identical = c["only_left"] == 0 and c["only_right"] == 0 and c["support_mismatch"] == 0
            rows.append({"min_sup": ms, "check": f"{name}_vs_mlxtend_fpgrowth", "value": int(identical), **c, "n_itemsets": len(r), "seconds": times[name]})
        store[ms] = res["fpgrowth"]
        comp = compression(res["fpgrowth"])
        lens = Counter(len(k) for k in res["fpgrowth"])
        comp_rows.append({"min_sup": ms, "min_count": min(res["fpgrowth"].values()) if res["fpgrowth"] else 0, **comp, "max_len": max(lens) if lens else 0, **{f"len_{k}": v for k, v in sorted(lens.items())}})
    for ms in EXTRA_COMPRESSION_SUPS:
        its = eclat(td.baskets, ms)
        comp = compression(its)
        lens = Counter(len(k) for k in its)
        comp_rows.append({"min_sup": ms, "min_count": min(its.values()), **comp, "max_len": max(lens), **{f"len_{k}": v for k, v in sorted(lens.items())}})
        del its
    eq = pd.DataFrame(rows)
    eq.to_csv(config.RESULTS / "mining_equivalence.csv", index=False)
    comp_df = pd.DataFrame(comp_rows).fillna(0)
    comp_df.to_csv(config.RESULTS / "mining_compression.csv", index=False)
    with (config.DATA_PROC / "itemsets.pkl").open("wb") as f:
        pickle.dump({"items": td.items, "n": n, "itemsets": store}, f)
    _plots(comp_df, store)
    _top_closed_maximal(store, td)
    return eq


def _top_closed_maximal(store: dict[float, Itemsets], td: TransactionData) -> None:
    from .transactions import item_descriptions

    desc = item_descriptions(pd.read_pickle(config.CLEAN_CACHE))
    ms = 0.01 if 0.01 in store else min(store)
    rows = []
    for kind, fn in (("closed", closed_itemsets), ("maximal", maximal_itemsets)):
        sets = fn(store[ms])
        top = sorted(((k, v) for k, v in sets.items() if len(k) >= 2), key=lambda kv: (-len(kv[0]), -kv[1]))[:25]
        for k, v in top:
            rows.append({"kind": kind, "min_sup": ms, "length": len(k), "support": v / td.n_transactions, "items": " + ".join(desc[td.items[i]] for i in k)})
    pd.DataFrame(rows).to_csv(config.RESULTS / "mining_top_closed_maximal.csv", index=False)


def _plots(comp: pd.DataFrame, store: dict[float, Itemsets]) -> None:
    plotting.setup()
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.8))
    x = np.arange(len(comp))
    w = 0.27
    for k, (col, lab) in enumerate((("frequent", "all frequent"), ("closed", "closed"), ("maximal", "maximal"))):
        axes[0].bar(x + (k - 1) * w, comp[col], w, label=lab)
    axes[0].set_yscale("log")
    axes[0].set_xticks(x, [f"{m:.1%}" for m in comp["min_sup"]])
    axes[0].set_xlabel("min_sup")
    axes[0].set_ylabel("number of itemsets (log)")
    axes[0].set_title("Frequent vs closed vs maximal itemsets")
    axes[0].legend()
    for ms, its in store.items():
        lens = Counter(len(k) for k in its)
        ks = sorted(lens)
        axes[1].plot(ks, [lens[k] for k in ks], marker="o", label=f"{ms:.1%}")
    axes[1].set_yscale("log")
    axes[1].set_xlabel("itemset length")
    axes[1].set_ylabel("count (log)")
    axes[1].set_title("Itemset length distribution")
    axes[1].legend(title="min_sup")
    plotting.save(fig, "mining_itemsets.png")


def main() -> None:
    eq = run()
    print(eq.to_string(index=False))
    print(pd.read_csv(config.RESULTS / "mining_compression.csv").to_string(index=False))


if __name__ == "__main__":
    main()
