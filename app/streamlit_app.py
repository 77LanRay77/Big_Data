"""Interactive rule explorer: `make demo` (needs `make data` first)."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from bda import config, demo, measures  # noqa: E402
from bda.transactions import item_descriptions  # noqa: E402

st.set_page_config(page_title="Online Retail – association rules", layout="wide")


@st.cache_data(show_spinner=False)
def load() -> tuple[pd.DataFrame, dict[str, str]]:
    df = pd.read_pickle(config.CLEAN_CACHE)
    return df, item_descriptions(df)


@st.cache_data(show_spinner="Mining rules …")
def rules_for(segment: str, min_sup: float, min_conf: float) -> pd.DataFrame:
    df, desc = load()
    return demo.mine_rules(demo.segment_frame(df, segment), min_sup, min_conf, desc)


if not config.CLEAN_CACHE.exists():
    st.error("Cleaned data not found. Run `make data` first.")
    st.stop()

df, desc = load()
st.title("Online Retail – association rule explorer")
st.caption("UCI Online Retail (2010-12 … 2011-12). Rules are mined live with the project's own FP-Growth (itemsets up to 4 items).")

with st.sidebar:
    segment = st.selectbox("Segment", demo.SEGMENTS)
    seg_df = demo.segment_frame(df, segment)
    n_inv = seg_df["InvoiceNo"].nunique()
    floor = demo.min_sup_floor(n_inv)
    choices = [m for m in demo.MIN_SUP_CHOICES if m >= floor]
    min_sup = st.select_slider("min_sup", options=sorted(choices), value=0.01 if 0.01 in choices else max(choices), format_func=lambda v: f"{v:.2%}")
    min_conf = st.slider("min_conf", 0.1, 0.9, 0.5, 0.05)
    query = st.text_input("Item (description or StockCode)", placeholder="e.g. REGENCY, 85123A, HERB MARKER")
    side = st.radio("Item appears in", ["either", "antecedent", "consequent"], horizontal=True)
    sort_by = st.selectbox("Sort by", demo.SORTABLE, index=demo.SORTABLE.index("kulczynski"))
    ascending = st.checkbox("Ascending", value=False)
    top_n = st.number_input("Show top N", 5, 1000, 50, 5)

st.write(f"**{segment}**: {n_inv:,} invoices · min_sup {min_sup:.2%} (≥ {int(min_sup * n_inv)} invoices) · min_conf {min_conf:.2f}")
rules = rules_for(segment, float(min_sup), float(min_conf))
if len(rules) == 0:
    st.warning("No rules for these settings — lower min_sup or min_conf.")
    st.stop()
view = demo.sort_rules(demo.filter_rules(rules, query, side), sort_by, ascending)
c1, c2, c3 = st.columns(3)
c1.metric("rules (all)", f"{len(rules):,}")
c2.metric("rules matching", f"{len(view):,}")
c3.metric("null-invariant sort", "yes" if sort_by in measures.NULL_INVARIANT else "no")
cols = ["rule", "support", "confidence", "lift", "kulczynski", "imbalance_ratio", "all_confidence", "max_confidence", "cosine", "jaccard", "leverage", "conviction", "chi2", "chi2_p"]
st.dataframe(view[cols].head(int(top_n)), use_container_width=True, hide_index=True, column_config={c: st.column_config.NumberColumn(format="%.4f") for c in cols[1:]})
st.download_button("Download CSV", view[cols].to_csv(index=False).encode(), file_name=f"rules_{segment}_{min_sup}.csv")
with st.expander("How to read the measures"):
    st.markdown(
        "- **Kulczynski** (≈0.5 = neutral) with **Imbalance Ratio** is recommended for sparse retail data (Wu, Chen & Han 2010).\n"
        "- **lift** and **χ²** grow with the number of transactions that contain neither item — they favour rare items.\n"
        "- Rules are directional; symmetric measures (lift, cosine, Kulczynski …) are identical for A→B and B→A."
    )
