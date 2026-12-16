"""Stage 5: performance experiments.

Every (algorithm, min_sup, sample fraction, repetition) runs in a fresh subprocess so that
peak RSS is measured cleanly and a hard timeout can be enforced. Timing runs do not use
tracemalloc (it slows allocation-heavy Python code 2-5x); one extra run per setting measures
the tracemalloc peak.
"""
from __future__ import annotations

import argparse
import json
import os
import pickle
import platform
import resource
import subprocess
import sys
import time
import tracemalloc
from pathlib import Path

import numpy as np
import pandas as pd

from . import config

ALGOS: tuple[str, ...] = ("apriori", "fpgrowth", "eclat", "mlxtend_apriori", "mlxtend_fpgrowth")
MIN_SUPS: tuple[float, ...] = (0.05, 0.03, 0.02, 0.015, 0.01, 0.0075, 0.005, 0.004, 0.003, 0.0025, 0.002)
FRACTIONS: tuple[float, ...] = (0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0)
SCALE_SUPS: tuple[float, ...] = (0.01, 0.005)
REPEATS: int = 5
TIMEOUT_S: int = 600
BASKETS: Path = config.DATA_PROC / "baskets.pkl"


def prepare() -> None:
    from .transactions import build

    td = build(pd.read_pickle(config.CLEAN_CACHE))
    with BASKETS.open("wb") as f:
        pickle.dump({"baskets": td.baskets, "n_items": td.n_items}, f)


def sample(baskets: list[list[int]], frac: float, seed: int) -> list[list[int]]:
    if frac >= 1.0:
        return baskets
    rng = np.random.default_rng(seed)
    idx = np.sort(rng.choice(len(baskets), size=int(round(frac * len(baskets))), replace=False))
    return [baskets[i] for i in idx]


def _rss_mb() -> float:
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return rss / 2**20 if sys.platform == "darwin" else rss / 1024  # macOS: bytes, Linux: KiB


class RssSampler:
    """Samples current RSS every ``interval`` seconds in a background thread.

    ru_maxrss is a high-water mark for the whole process and would include the data-loading
    peak, so the algorithm's own peak is measured as max(current RSS) - RSS before the call.
    """

    def __init__(self, interval: float = 0.005) -> None:
        import threading

        import psutil

        self._proc = psutil.Process()
        self._interval = interval
        self._stop = threading.Event()
        self.base = self._proc.memory_info().rss
        self.peak = self.base
        self._t = threading.Thread(target=self._loop, daemon=True)

    def _loop(self) -> None:
        while not self._stop.is_set():
            self.peak = max(self.peak, self._proc.memory_info().rss)
            self._stop.wait(self._interval)

    def __enter__(self) -> RssSampler:
        self._t.start()
        return self

    def __exit__(self, *exc: object) -> None:
        self.peak = max(self.peak, self._proc.memory_info().rss)
        self._stop.set()
        self._t.join()

    @property
    def delta_mb(self) -> float:
        return (self.peak - self.base) / 2**20


def worker(algo: str, ms: float, frac: float, seed: int, trace: bool) -> dict[str, float]:
    with BASKETS.open("rb") as f:
        data = pickle.load(f)
    baskets = sample(data["baskets"], frac, seed)
    frame = None
    if algo.startswith("mlxtend"):
        import scipy.sparse as sp

        n_items = data["n_items"]
        indptr = np.cumsum([0] + [len(b) for b in baskets])
        indices = np.fromiter((i for b in baskets for i in b), dtype=np.int64)
        mat = sp.csr_matrix((np.ones(len(indices), dtype=bool), indices, indptr), shape=(len(baskets), n_items))
        keep = np.asarray(mat.sum(axis=0)).ravel() > 0
        # sparse DataFrame, the input format mlxtend recommends for sparse data (D21)
        frame = pd.DataFrame.sparse.from_spmatrix(mat[:, keep], columns=[str(i) for i in np.flatnonzero(keep)])
    import gc

    gc.collect()
    rss0 = _rss_mb()
    if trace:
        tracemalloc.start()
    sampler = RssSampler()
    sampler.__enter__()
    t0 = time.perf_counter()
    if algo == "mlxtend_apriori":
        from mlxtend.frequent_patterns import apriori as fn

        n_sets = len(fn(frame, min_support=ms, low_memory=True))
    elif algo == "mlxtend_fpgrowth":
        from mlxtend.frequent_patterns import fpgrowth as fn2

        n_sets = len(fn2(frame, min_support=ms))
    else:
        from .fim import ALGORITHMS

        n_sets = len(ALGORITHMS[algo](baskets, ms))
    secs = time.perf_counter() - t0
    sampler.__exit__()
    out = {"seconds": secs, "n_itemsets": n_sets, "peak_rss_mb": _rss_mb(), "rss_before_mb": rss0, "rss_delta_mb": sampler.delta_mb, "n_transactions": len(baskets)}
    if trace:
        out["tracemalloc_peak_mb"] = tracemalloc.get_traced_memory()[1] / 2**20
        tracemalloc.stop()
    return out


def run_one(algo: str, ms: float, frac: float, seed: int, trace: bool, timeout: int) -> dict[str, object]:
    cmd = [sys.executable, "-m", "bda.benchmark", "--worker", algo, str(ms), str(frac), str(seed), str(int(trace))]
    env = {**os.environ, "PYTHONPATH": str(config.ROOT / "src"), "PYTHONHASHSEED": "42"}
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=env, check=False)
    except subprocess.TimeoutExpired:
        return {"status": "timeout"}
    if p.returncode != 0:
        return {"status": "error", "stderr": p.stderr[-500:]}
    return {"status": "ok", **json.loads(p.stdout.strip().splitlines()[-1])}


def environment() -> dict[str, object]:
    import importlib.metadata as md

    import psutil

    cpu = platform.processor()
    try:
        with open("/proc/cpuinfo") as f:
            cpu = next(line.split(":", 1)[1].strip() for line in f if line.startswith("model name"))
    except (OSError, StopIteration):
        pass
    return {
        "cpu": cpu,
        "logical_cores": psutil.cpu_count(),
        "physical_cores": psutil.cpu_count(logical=False),
        "ram_gb": round(psutil.virtual_memory().total / 2**30, 1),
        "os": platform.platform(),
        "python": platform.python_version(),
        **{pkg: md.version(pkg) for pkg in ("numpy", "pandas", "scipy", "mlxtend")},
        "repeats": REPEATS,
        "timeout_s": TIMEOUT_S,
        "date": time.strftime("%Y-%m-%d %H:%M:%S %Z"),
    }


def sweep(settings: list[tuple[str, float, float]], experiment: str, repeats: int, timeout: int, out_csv: Path) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    timed_out: set[tuple[str, float]] = set()  # (algo, frac) whose higher-sup run already timed out
    for algo, ms, frac in settings:
        if (algo, frac) in timed_out:
            rows.append({"experiment": experiment, "algorithm": algo, "min_sup": ms, "fraction": frac, "status": "skipped_after_timeout"})
            continue
        times, rss, n_sets = [], [], set()
        status = "ok"
        for rep in range(repeats):
            r = run_one(algo, ms, frac, config.SEED, False, timeout)
            if r["status"] != "ok":
                status = str(r["status"])
                break
            times.append(float(r["seconds"]))  # type: ignore[arg-type]
            rss.append(float(r["rss_delta_mb"]))  # type: ignore[arg-type]
            n_sets.add(int(r["n_itemsets"]))  # type: ignore[call-overload]
            n_tx = r["n_transactions"]
        row: dict[str, object] = {"experiment": experiment, "algorithm": algo, "min_sup": ms, "fraction": frac, "status": status, "runs": len(times)}
        if times:
            tr = run_one(algo, ms, frac, config.SEED, True, timeout * 3)
            row.update(
                n_transactions=n_tx,
                n_itemsets=n_sets.pop() if len(n_sets) == 1 else -1,
                time_mean=float(np.mean(times)),
                time_std=float(np.std(times, ddof=1)) if len(times) > 1 else 0.0,
                time_min=float(np.min(times)),
                rss_delta_mb_mean=float(np.mean(rss)),
                tracemalloc_peak_mb=tr.get("tracemalloc_peak_mb", np.nan),
            )
        if status == "timeout":
            timed_out.add((algo, frac))
        rows.append(row)
        print(json.dumps(row), flush=True)
        pd.DataFrame(rows).to_csv(out_csv, index=False)
    return pd.DataFrame(rows)


def plots(bench: pd.DataFrame, scale: pd.DataFrame) -> None:
    from . import plotting
    from .plotting import plt

    plotting.setup()
    ok = bench[bench["status"] == "ok"]
    fig, axes = plt.subplots(1, 3, figsize=(17, 4.6))
    for k, algo in enumerate(ALGOS):
        d = ok[ok["algorithm"] == algo].sort_values("min_sup")
        style = "--" if algo.startswith("mlxtend") else "-"
        axes[0].errorbar(d["min_sup"] * 100, d["time_mean"], yerr=d["time_std"], marker="o", ls=style, capsize=2, label=algo, color=plotting.PALETTE[k])
        axes[1].plot(d["min_sup"] * 100, d["rss_delta_mb_mean"].clip(lower=1), marker="o", ls=style, label=algo, color=plotting.PALETTE[k])
        to = bench[(bench["algorithm"] == algo) & (bench["status"] != "ok")]
        if len(to):
            axes[0].scatter(to["min_sup"] * 100, [TIMEOUT_S] * len(to), marker="x", s=60, color=plotting.PALETTE[k])
    n_sets = ok.groupby("min_sup")["n_itemsets"].max()
    axes[2].plot(n_sets.index * 100, n_sets.values, marker="o", color="k")
    ticks = [5, 3, 2, 1, 0.5, 0.3, 0.2]
    for ax in axes:
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_xticks(ticks, [f"{t:g}" for t in ticks])
        ax.xaxis.set_minor_formatter(plt.NullFormatter())
        ax.set_xlabel("min_sup (%) — log")
        ax.invert_xaxis()
    axes[0].axhline(TIMEOUT_S, color="grey", ls=":", lw=1)
    axes[0].set_ylabel("seconds (mean ± sd of 5 runs, log)")
    axes[0].set_title("Run time  (× = timeout)")
    axes[1].set_ylabel("peak RSS increase, MB (log)")
    axes[1].set_title("Memory (peak RSS over baseline)")
    axes[2].set_ylabel("frequent itemsets (log)")
    axes[2].set_title("Output size")
    axes[0].legend(fontsize=8)
    plotting.save(fig, "benchmark_minsup.png")

    if len(scale):
        sok = scale[scale["status"] == "ok"]
        sups = sorted(sok["min_sup"].unique(), reverse=True)
        fig, axes = plt.subplots(1, len(sups), figsize=(6 * len(sups), 4.2), squeeze=False)
        for ax, ms in zip(axes[0], sups, strict=True):
            for k, algo in enumerate(ALGOS):
                d = sok[(sok["algorithm"] == algo) & (sok["min_sup"] == ms)].sort_values("fraction")
                ax.errorbar(d["n_transactions"], d["time_mean"], yerr=d["time_std"], marker="o", ls="--" if algo.startswith("mlxtend") else "-", capsize=2, label=algo, color=plotting.PALETTE[k])
            ax.set_xscale("log")
            ax.set_yscale("log")
            ax.set_xlabel("transactions (log)")
            ax.set_ylabel("seconds (log)")
            ax.set_title(f"Scalability at min_sup={ms:.1%}")
        axes[0][0].legend(fontsize=8)
        plotting.save(fig, "benchmark_scalability.png")


def scaling_exponents(scale: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (algo, ms), d in scale[scale["status"] == "ok"].groupby(["algorithm", "min_sup"]):
        if len(d) >= 3:
            slope, intercept = np.polyfit(np.log(d["n_transactions"].astype(float)), np.log(d["time_mean"].astype(float)), 1)
            rows.append({"algorithm": algo, "min_sup": ms, "loglog_slope": slope, "points": len(d)})
    return pd.DataFrame(rows)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--worker", nargs=5)
    ap.add_argument("--quick", action="store_true", help="few points, 2 repeats (smoke test)")
    ap.add_argument("--plots-only", action="store_true")
    args = ap.parse_args()
    if args.worker:
        algo, ms, frac, seed, trace = args.worker
        print(json.dumps(worker(algo, float(ms), float(frac), int(seed), bool(int(trace)))))
        return
    R = config.RESULTS
    if args.plots_only:
        plots(pd.read_csv(R / "benchmark.csv"), pd.read_csv(R / "benchmark_scalability.csv"))
        return
    prepare()
    (R / "benchmark_env.json").write_text(json.dumps(environment(), indent=2))
    sups: tuple[float, ...]
    fracs: tuple[float, ...]
    scale_sups: tuple[float, ...]
    if args.quick:
        sups, fracs, reps, scale_sups, tag = (0.05, 0.02, 0.01), (0.25, 1.0), 2, (0.01,), "_quick"
    else:
        sups, fracs, reps, scale_sups, tag = MIN_SUPS, FRACTIONS, REPEATS, SCALE_SUPS, ""
    bench = sweep([(a, ms, 1.0) for a in ALGOS for ms in sups], "minsup", reps, TIMEOUT_S, R / f"benchmark{tag}.csv")
    scale = sweep([(a, ms, fr) for ms in scale_sups for a in ALGOS for fr in fracs], "scalability", reps, TIMEOUT_S, R / f"benchmark_scalability{tag}.csv")
    scaling_exponents(scale).to_csv(R / f"benchmark_scaling_exponents{tag}.csv", index=False)
    if not tag:
        plots(bench, scale)


if __name__ == "__main__":
    main()
