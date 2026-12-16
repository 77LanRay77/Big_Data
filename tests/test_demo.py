from __future__ import annotations

import pandas as pd
import pytest

from bda import demo


def _df() -> pd.DataFrame:
    rows = []
    baskets = [["a", "b"]] * 6 + [["a", "c"]] * 2 + [["b"]] * 2
    for k, b in enumerate(baskets):
        for it in b:
            rows.append({"InvoiceNo": str(k), "StockCode": it, "Description": it.upper() + " THING", "InvoiceDate": pd.Timestamp("2011-01-01") + pd.DateOffset(months=k), "Country": "United Kingdom" if k % 2 else "France"})
    return pd.DataFrame(rows)


def test_segment_frame() -> None:
    df = _df()
    assert len(demo.segment_frame(df, "All")) == len(df)
    uk = demo.segment_frame(df, "United Kingdom")
    ov = demo.segment_frame(df, "Overseas")
    assert len(uk) + len(ov) == len(df)
    fest = demo.segment_frame(df, "Festive (Sep-Nov)")
    assert set(fest["InvoiceDate"].dt.month) <= {9, 10, 11}
    with pytest.raises(ValueError):
        demo.segment_frame(df, "Mars")


def test_mine_filter_sort() -> None:
    df = _df()
    desc = {"a": "APPLE THING", "b": "BANANA THING", "c": "CHERRY THING"}
    r = demo.mine_rules(df, 0.2, 0.5, desc)
    assert len(r) > 0
    only_c = demo.filter_rules(r, "cherry", "either")
    assert all("CHERRY" in t for t in only_c["rule"])
    cons_b = demo.filter_rules(r, "b", "consequent")
    assert all(t == ("b",) for t in cons_b["consequent_codes"])
    s = demo.sort_rules(r, "lift")
    assert s["lift"].is_monotonic_decreasing
    with pytest.raises(KeyError):
        demo.sort_rules(r, "nope")
    assert demo.filter_rules(r, "", "either") is r


def test_min_sup_floor() -> None:
    assert demo.min_sup_floor(1500) == pytest.approx(0.01)


def test_i18n_tables_complete() -> None:
    from bda import demo_i18n as i18n

    assert set(i18n.TEXT["zh"]) == set(i18n.TEXT["en"])
    assert set(i18n.SEGMENT_LABELS["zh"]) == set(demo.SEGMENTS)
    assert set(i18n.SIDE_LABELS["zh"]) == {"either", "antecedent", "consequent"}
    assert set(demo.SORTABLE) <= set(i18n.MEASURE_LABELS["zh"])
    assert i18n.label(i18n.MEASURE_LABELS, "en", "lift") == "lift"
    assert i18n.t("xx", "title") == i18n.TEXT["en"]["title"]
