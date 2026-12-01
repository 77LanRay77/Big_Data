"""Association rules as a recommender, evaluated with leave-one-out on held-out baskets."""
from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from scipy import stats

from . import config


@dataclass
class RuleRecommender:
    """Score candidate item y for a basket S by the best rule X -> {y} with X ⊆ S, y ∉ S.

    ``score`` selects the measure used to rank (confidence, lift, kulczynski, ...).
    Missing slots are optionally back-filled with globally popular items (hybrid).
    """

    rules: pd.DataFrame
    score: str = "confidence"
    popularity: Sequence[str] = ()
    backfill: bool = False
    _index: dict[str, list[tuple[frozenset[str], str, float]]] = field(default_factory=dict, init=False)

    def __post_init__(self) -> None:
        single = self.rules[self.rules["consequent_codes"].map(len) == 1]
        idx: dict[str, list[tuple[frozenset[str], str, float]]] = defaultdict(list)
        for ant, con, sc in zip(single["antecedent_codes"], single["consequent_codes"], single[self.score], strict=True):
            key = min(ant)  # index each rule once, under its smallest antecedent item
            idx[key].append((frozenset(ant), con[0], float(sc)))
        self._index = dict(idx)

    def recommend(self, basket: frozenset[str], k: int) -> list[str]:
        best: dict[str, float] = {}
        for item in basket:
            for ant, con, sc in self._index.get(item, ()):
                if con in basket or not ant <= basket:
                    continue
                if sc > best.get(con, -np.inf):
                    best[con] = sc
        recs = [i for i, _ in sorted(best.items(), key=lambda kv: (-kv[1], kv[0]))[:k]]
        if self.backfill and len(recs) < k:
            for i in self.popularity:
                if len(recs) >= k:
                    break
                if i not in basket and i not in recs:
                    recs.append(i)
        return recs


@dataclass
class PopularityRecommender:
    popularity: Sequence[str]

    def recommend(self, basket: frozenset[str], k: int) -> list[str]:
        out: list[str] = []
        for i in self.popularity:
            if i not in basket:
                out.append(i)
                if len(out) == k:
                    break
        return out


@dataclass
class CooccurrenceRecommender:
    """Item-to-item baseline: score(y) = Σ_{x∈S} P(y|x) from pairwise co-occurrence counts."""

    baskets: Sequence[frozenset[str]]
    top_per_item: int = 50
    _nbrs: dict[str, list[tuple[str, float]]] = field(default_factory=dict, init=False)

    def __post_init__(self) -> None:
        cnt: dict[str, int] = defaultdict(int)
        pair: dict[tuple[str, str], int] = defaultdict(int)
        for basket in self.baskets:
            items = sorted(basket)
            for i in items:
                cnt[i] += 1
            if len(items) > 200:  # skip giant wholesale baskets for pair counting (O(k^2))
                continue
            for x in range(len(items)):
                for y in range(x + 1, len(items)):
                    pair[(items[x], items[y])] += 1
        nb: dict[str, list[tuple[str, float]]] = defaultdict(list)
        for (x1, x2), c in pair.items():
            if c < 3:
                continue
            nb[x1].append((x2, c / cnt[x1]))
            nb[x2].append((x1, c / cnt[x2]))
        self._nbrs = {k: sorted(v, key=lambda t: -t[1])[: self.top_per_item] for k, v in nb.items()}

    def recommend(self, basket: frozenset[str], k: int) -> list[str]:
        sc: dict[str, float] = defaultdict(float)
        for x in basket:
            for y, p in self._nbrs.get(x, ()):
                if y not in basket:
                    sc[y] += p
        return [i for i, _ in sorted(sc.items(), key=lambda kv: (-kv[1], kv[0]))[:k]]


def loo_cases(baskets: Sequence[frozenset[str]], seed: int = config.SEED, min_size: int = 2, repeats: int = 1) -> list[tuple[frozenset[str], str]]:
    """One random hidden item per eligible basket (per repeat)."""
    rng = np.random.default_rng(seed)
    cases: list[tuple[frozenset[str], str]] = []
    for _ in range(repeats):
        for b in baskets:
            if len(b) < min_size:
                continue
            items = sorted(b)
            h = items[int(rng.integers(len(items)))]
            cases.append((b - {h}, h))
    return cases


def evaluate(model: object, cases: Sequence[tuple[frozenset[str], str]], ks: Sequence[int] = (1, 3, 5, 10)) -> tuple[dict[str, float], np.ndarray]:
    """Return metrics and the per-case hit matrix (cases x ks) for paired tests."""
    kmax = max(ks)
    hits = np.zeros((len(cases), len(ks)), dtype=bool)
    n_recs = np.zeros(len(cases))
    for c, (basket, hidden) in enumerate(cases):
        recs = model.recommend(basket, kmax)  # type: ignore[attr-defined]
        n_recs[c] = len(recs)
        for j, k in enumerate(ks):
            hits[c, j] = hidden in recs[:k]
    out: dict[str, float] = {"cases": len(cases), "coverage": float((n_recs > 0).mean()), "mean_recs": float(n_recs.mean())}
    for j, k in enumerate(ks):
        hr = float(hits[:, j].mean())
        out[f"hit@{k}"] = hr
        # precision@K with one relevant item = hits / K (recommendation lists shorter than K count as K)
        out[f"precision@{k}"] = hr / k
    return out, hits


def bootstrap_ci(x: np.ndarray, n_boot: int = 1000, seed: int = config.SEED, alpha: float = 0.05) -> tuple[float, float]:
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(x), size=(n_boot, len(x)))
    means = x[idx].mean(axis=1)
    return float(np.quantile(means, alpha / 2)), float(np.quantile(means, 1 - alpha / 2))


def mcnemar(a: np.ndarray, b: np.ndarray) -> tuple[int, int, float]:
    """Exact McNemar test on paired binary outcomes; returns (a_only, b_only, p)."""
    a_only = int((a & ~b).sum())
    b_only = int((~a & b).sum())
    n = a_only + b_only
    p = 1.0 if n == 0 else float(stats.binomtest(a_only, n, 0.5).pvalue)
    return a_only, b_only, p
