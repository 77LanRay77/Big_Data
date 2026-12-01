from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from bda import cleaning, config, data, transactions
from conftest import requires_data


def test_sha256(tmp_path: Path) -> None:
    p = tmp_path / "x.bin"
    p.write_bytes(b"abc")
    assert data.sha256_of(p) == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"


def test_download_rejects_bad_hash(tmp_path: Path) -> None:
    p = tmp_path / "f.zip"
    p.write_bytes(b"not the dataset")
    with pytest.raises(ValueError):
        data.download(dest=p, expected_sha256="0" * 64)


def test_non_product_mask() -> None:
    s = pd.Series(["POST", "85123A", "gift_0001_20", "M", "m", "DCGS0003", "BANK CHARGES"])
    assert cleaning.is_non_product(s).tolist() == [True, False, True, True, True, False, True]


def test_clean_toy(toy_raw: pd.DataFrame) -> None:
    out, log = cleaning.clean(toy_raw)
    assert set(out["InvoiceNo"]) == {"1", "2", "8"}
    assert sorted(out[out.InvoiceNo == "1"]["StockCode"]) == ["A", "Y"]
    assert "POST" not in set(out["StockCode"])
    assert out["Description"].notna().all()
    assert list(log["step"]) == [s.name for s in cleaning.STEPS]
    # rows strictly non-increasing and removed counts are consistent
    assert (log["rows"].diff().fillna(0) <= 0).all()
    assert (log["removed_rows"].iloc[1:] == -log["rows"].diff().iloc[1:]).all()
    assert log["rows"].iloc[-1] == len(out)


def test_clean_is_idempotent(toy_raw: pd.DataFrame) -> None:
    once, _ = cleaning.clean(toy_raw)
    twice, _ = cleaning.clean(once)
    pd.testing.assert_frame_equal(once, twice)


def test_transactions_from_baskets() -> None:
    td = transactions.from_baskets([["b", "a"], ["a"], ["c", "a", "a"]])
    assert td.items == ["a", "b", "c"]
    assert td.baskets == [[0, 1], [0], [0, 2]]
    assert td.matrix.shape == (3, 3)
    assert td.matrix.sum() == 5
    assert td.dense_frame().sum().tolist() == [3, 1, 1]


def test_build_from_frame(toy_raw: pd.DataFrame) -> None:
    out, _ = cleaning.clean(toy_raw)
    td = transactions.build(out)
    assert td.n_transactions == 3
    assert td.invoices == ["1", "2", "8"]


@requires_data
@pytest.mark.slow
def test_real_data_matches_proposal() -> None:
    raw = data.load_raw()
    assert len(raw) == 541_909
    out, _ = cleaning.clean(raw)
    assert out["InvoiceNo"].nunique() == 19_773
    assert out["StockCode"].nunique() == 3_907
    mean = out.groupby("InvoiceNo")["StockCode"].nunique().mean()
    assert 25.5 < mean < 26.5
    assert config.DATA_SHA256 == data.sha256_of(config.DATA_ZIP)
