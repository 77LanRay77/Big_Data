"""FP-Growth (Han, Pei & Yin 2000): FP-tree + recursive mining of conditional pattern bases."""
from __future__ import annotations

from collections.abc import Iterable
from itertools import combinations

from .common import Itemsets, Transactions, min_count_for


class FPNode:
    __slots__ = ("item", "count", "parent", "children", "link")

    def __init__(self, item: int, parent: FPNode | None) -> None:
        self.item = item
        self.count = 0
        self.parent = parent
        self.children: dict[int, FPNode] = {}
        self.link: FPNode | None = None


class FPTree:
    """FP-tree with a header table of node-links.

    Items inside a path are ordered by descending global frequency (ties by item id),
    which maximises prefix sharing and therefore compression.
    """

    def __init__(self, weighted_paths: Iterable[tuple[list[int], int]], min_count: int) -> None:
        paths = list(weighted_paths)
        counts: dict[int, int] = {}
        for path, w in paths:
            for i in path:
                counts[i] = counts.get(i, 0) + w
        self.counts = {i: c for i, c in counts.items() if c >= min_count}
        self.order = {i: r for r, i in enumerate(sorted(self.counts, key=lambda x: (-self.counts[x], x)))}
        self.root = FPNode(-1, None)
        self.heads: dict[int, FPNode] = {}
        self.tails: dict[int, FPNode] = {}
        self.n_nodes = 0
        for path, w in paths:
            items = sorted((i for i in path if i in self.counts), key=self.order.__getitem__)
            if items:
                self._insert(items, w)

    def _insert(self, items: list[int], w: int) -> None:
        node = self.root
        for i in items:
            child = node.children.get(i)
            if child is None:
                child = FPNode(i, node)
                node.children[i] = child
                self.n_nodes += 1
                if i in self.tails:
                    self.tails[i].link = child
                else:
                    self.heads[i] = child
                self.tails[i] = child
            child.count += w
            node = child

    def single_path(self) -> list[tuple[int, int]] | None:
        path: list[tuple[int, int]] = []
        node = self.root
        while node.children:
            if len(node.children) > 1:
                return None
            node = next(iter(node.children.values()))
            path.append((node.item, node.count))
        return path

    def conditional_base(self, item: int) -> list[tuple[list[int], int]]:
        base: list[tuple[list[int], int]] = []
        node = self.heads.get(item)
        while node is not None:
            path: list[int] = []
            p = node.parent
            while p is not None and p.item != -1:
                path.append(p.item)
                p = p.parent
            if path:
                base.append((path, node.count))
            node = node.link
        return base


def _mine(tree: FPTree, suffix: tuple[int, ...], min_count: int, out: Itemsets, max_len: int | None) -> None:
    if max_len is not None and len(suffix) >= max_len:
        return
    sp = tree.single_path()
    if sp is not None:
        # every combination of a single path is frequent with support = min count in it
        room = len(sp) if max_len is None else min(len(sp), max_len - len(suffix))
        for k in range(1, room + 1):
            for combo in combinations(sp, k):
                out[tuple(sorted(suffix + tuple(i for i, _ in combo)))] = min(c for _, c in combo)
        return
    # least frequent first (bottom of the header table)
    for item in sorted(tree.counts, key=lambda x: (tree.counts[x], -tree.order[x]), reverse=False):
        new_suffix = suffix + (item,)
        out[tuple(sorted(new_suffix))] = tree.counts[item]
        base = tree.conditional_base(item)
        if base and (max_len is None or len(new_suffix) < max_len):
            sub = FPTree(base, min_count)
            if sub.counts:
                _mine(sub, new_suffix, min_count, out, max_len)


def build_tree(transactions: Transactions, min_sup: float) -> tuple[FPTree, int]:
    min_count = min_count_for(min_sup, len(transactions))
    return FPTree(((list(set(t)), 1) for t in transactions), min_count), min_count


def fpgrowth(transactions: Transactions, min_sup: float, max_len: int | None = None) -> Itemsets:
    if len(transactions) == 0:
        return {}
    tree, min_count = build_tree(transactions, min_sup)
    out: Itemsets = {}
    _mine(tree, (), min_count, out, max_len)
    return out
