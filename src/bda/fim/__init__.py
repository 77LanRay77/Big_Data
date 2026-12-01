"""Frequent itemset mining algorithms implemented from scratch."""
from .apriori import apriori
from .common import Itemsets, min_count_for, to_frame
from .condensed import closed_itemsets, maximal_itemsets
from .eclat import eclat
from .fpgrowth import fpgrowth

ALGORITHMS = {"apriori": apriori, "fpgrowth": fpgrowth, "eclat": eclat}

__all__ = [
    "ALGORITHMS",
    "Itemsets",
    "apriori",
    "closed_itemsets",
    "eclat",
    "fpgrowth",
    "maximal_itemsets",
    "min_count_for",
    "to_frame",
]
