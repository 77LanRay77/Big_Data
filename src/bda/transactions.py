"""Invoice-level baskets and one-hot sparse encodings."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
import scipy.sparse as sp


@dataclass
class TransactionData:
    """Baskets as item-id lists plus a CSR one-hot matrix (rows = invoices)."""

    invoices: list[str]
    items: list[str]  # item id -> StockCode
    baskets: list[list[int]]  # sorted item ids per invoice
    matrix: sp.csr_matrix  # n_invoices x n_items, dtype bool

    @property
    def n_transactions(self) -> int:
        return len(self.baskets)

    @property
    def n_items(self) -> int:
        return len(self.items)

    def to_frame(self) -> pd.DataFrame:
        """Sparse boolean DataFrame (for mlxtend)."""
        return pd.DataFrame.sparse.from_spmatrix(self.matrix.astype(bool), columns=self.items)

    def dense_frame(self) -> pd.DataFrame:
        return pd.DataFrame(self.matrix.toarray().astype(bool), columns=self.items)


def from_baskets(baskets: list[list[str]] | list[set[str]], invoices: list[str] | None = None) -> TransactionData:
    items = sorted({i for b in baskets for i in b})
    idx = {it: k for k, it in enumerate(items)}
    ids = [sorted({idx[i] for i in b}) for b in baskets]
    indptr = np.zeros(len(ids) + 1, dtype=np.int64)
    indptr[1:] = np.cumsum([len(b) for b in ids])
    indices = np.fromiter((i for b in ids for i in b), dtype=np.int64, count=int(indptr[-1]))
    data = np.ones(len(indices), dtype=bool)
    mat = sp.csr_matrix((data, indices, indptr), shape=(len(ids), len(items)))
    inv = invoices if invoices is not None else [str(k) for k in range(len(ids))]
    return TransactionData(inv, items, ids, mat)


def build(df: pd.DataFrame, item_col: str = "StockCode", invoice_col: str = "InvoiceNo") -> TransactionData:
    grouped = df.groupby(invoice_col, sort=True)[item_col].agg(lambda s: sorted(set(s)))
    return from_baskets(list(grouped.values), [str(i) for i in grouped.index])


def item_descriptions(df: pd.DataFrame) -> dict[str, str]:
    """Most frequent description per StockCode."""
    mode = df.groupby("StockCode")["Description"].agg(lambda s: s.value_counts().index[0])
    return {str(k): str(v) for k, v in mode.items()}
