"""Interactive rule explorer (English / 繁體中文).

`make demo` (English) or `make demo-zh` (繁體中文); needs `make data` first.
The language can also be switched in the sidebar, or set with `?lang=zh` in the URL.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from bda import config, demo, measures  # noqa: E402
from bda.demo_i18n import LANGS, MEASURE_LABELS, SEGMENT_LABELS, SIDE_LABELS, label, t  # noqa: E402
from bda.transactions import item_descriptions  # noqa: E402

default_lang = st.query_params.get("lang", os.environ.get("BDA_LANG", "en"))
if default_lang not in LANGS:
    default_lang = "en"
if "lang" not in st.session_state:
    st.session_state["lang"] = default_lang
lang: str = st.session_state["lang"]

st.set_page_config(page_title=t(lang, "page_title"), layout="wide")


@st.cache_data(show_spinner=False)
def load() -> tuple[pd.DataFrame, dict[str, str]]:
    df = pd.read_pickle(config.CLEAN_CACHE)
    return df, item_descriptions(df)


@st.cache_data(show_spinner=False)
def rules_for(segment: str, min_sup: float, min_conf: float) -> pd.DataFrame:
    df, desc = load()
    return demo.mine_rules(demo.segment_frame(df, segment), min_sup, min_conf, desc)


if not config.CLEAN_CACHE.exists():
    st.error(t(lang, "no_data"))
    st.stop()

with st.sidebar:
    lang = st.radio(t(lang, "language"), list(LANGS), format_func=LANGS.__getitem__, horizontal=True, key="lang")

df, desc = load()
st.title(t(lang, "title"))
st.caption(t(lang, "caption"))

with st.sidebar:
    segment = st.selectbox(t(lang, "segment"), demo.SEGMENTS, format_func=lambda s: label(SEGMENT_LABELS, lang, s))
    seg_df = demo.segment_frame(df, segment)
    n_inv = seg_df["InvoiceNo"].nunique()
    floor = demo.min_sup_floor(n_inv)
    choices = [m for m in demo.MIN_SUP_CHOICES if m >= floor]
    min_sup = st.select_slider(t(lang, "min_sup"), options=sorted(choices), value=0.01 if 0.01 in choices else max(choices), format_func=lambda v: f"{v:.2%}")
    min_conf = st.slider(t(lang, "min_conf"), 0.1, 0.9, 0.5, 0.05)
    query = st.text_input(t(lang, "query"), placeholder=t(lang, "query_ph"))
    side = st.radio(t(lang, "side"), ["either", "antecedent", "consequent"], format_func=lambda s: label(SIDE_LABELS, lang, s), horizontal=True)
    sort_by = st.selectbox(t(lang, "sort_by"), demo.SORTABLE, index=demo.SORTABLE.index("kulczynski"), format_func=lambda m: label(MEASURE_LABELS, lang, m))
    ascending = st.checkbox(t(lang, "ascending"), value=False)
    top_n = st.number_input(t(lang, "top_n"), 5, 1000, 50, 5)

st.write(t(lang, "summary").format(segment=label(SEGMENT_LABELS, lang, segment), n_inv=n_inv, min_sup=min_sup, min_cnt=int(min_sup * n_inv), min_conf=min_conf))
with st.spinner(t(lang, "mining")):
    rules = rules_for(segment, float(min_sup), float(min_conf))
if len(rules) == 0:
    st.warning(t(lang, "no_rules"))
    st.stop()
view = demo.sort_rules(demo.filter_rules(rules, query, side), sort_by, ascending)
c1, c2, c3 = st.columns(3)
c1.metric(t(lang, "m_all"), f"{len(rules):,}")
c2.metric(t(lang, "m_match"), f"{len(view):,}")
c3.metric(t(lang, "m_null"), t(lang, "yes") if sort_by in measures.NULL_INVARIANT else t(lang, "no"))
cols = ["rule", "support", "confidence", "lift", "kulczynski", "imbalance_ratio", "all_confidence", "max_confidence", "cosine", "jaccard", "leverage", "conviction", "chi2", "chi2_p"]
shown = view[cols].head(int(top_n)).rename(columns=lambda c: label(MEASURE_LABELS, lang, c))
num_cols = [label(MEASURE_LABELS, lang, c) for c in cols[1:]]
st.dataframe(shown, width="stretch", hide_index=True, column_config={c: st.column_config.NumberColumn(format="%.4f") for c in num_cols})
csv = view[cols].rename(columns=lambda c: label(MEASURE_LABELS, lang, c)).to_csv(index=False).encode("utf-8-sig")
st.download_button(t(lang, "download"), csv, file_name=f"rules_{segment}_{min_sup}.csv")
with st.expander(t(lang, "help_title")):
    st.markdown(t(lang, "help"))
