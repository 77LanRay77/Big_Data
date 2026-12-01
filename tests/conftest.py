from __future__ import annotations

import pandas as pd
import pytest

from bda import config


@pytest.fixture
def toy_raw() -> pd.DataFrame:
    rows = [
        # InvoiceNo, StockCode, Description, Quantity, Date, Price, Customer, Country
        ("1", "A", "apple", 1, "2011-01-01 10:00", 1.0, 10.0, "UK"),
        ("1", "Y", "banana", 2, "2011-01-01 10:00", 1.0, 10.0, "UK"),
        ("1", "Y", "banana", 2, "2011-01-01 10:00", 1.0, 10.0, "UK"),  # exact duplicate
        ("1", "POST", "POSTAGE", 1, "2011-01-01 10:00", 5.0, 10.0, "UK"),
        ("2", "A", "apple", 3, "2011-02-01 11:00", 1.0, 11.0, "France"),
        ("2", "C", None, 1, "2011-02-01 11:00", 1.0, 11.0, "France"),  # missing description
        ("3", "A", "apple", -1, "2011-02-02 11:00", 1.0, 11.0, "France"),  # qty <= 0
        ("C4", "A", "apple", -1, "2011-03-01 12:00", 1.0, 10.0, "UK"),  # cancellation
        ("5", "Y", "banana", 1, "2011-03-02 12:00", 0.0, None, "UK"),  # price 0
        ("6", "gift_0001_10", "voucher", 1, "2011-03-03 12:00", 10.0, 12.0, "UK"),
        ("A7", "B", "Adjust bad debt", 1, "2011-03-03 12:00", -5.0, None, "UK"),
        ("8", "A", "apple", 1, "2011-03-04 09:00", 1.0, 12.0, "UK"),
        ("8", "C", "cherry", 1, "2011-03-04 09:00", 2.0, 12.0, "UK"),
    ]
    df = pd.DataFrame(rows, columns=["InvoiceNo", "StockCode", "Description", "Quantity", "InvoiceDate", "UnitPrice", "CustomerID", "Country"])
    df["InvoiceDate"] = pd.to_datetime(df["InvoiceDate"])
    return df


requires_data = pytest.mark.skipif(not config.DATA_ZIP.exists(), reason="raw data not downloaded")
