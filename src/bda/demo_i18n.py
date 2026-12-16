"""UI strings for the Streamlit demo (English / 繁體中文)."""
from __future__ import annotations

LANGS: dict[str, str] = {"zh": "繁體中文", "en": "English"}

TEXT: dict[str, dict[str, str]] = {
    "en": {
        "page_title": "Online Retail – association rules",
        "title": "Online Retail – association rule explorer",
        "caption": "UCI Online Retail (2010-12 … 2011-12). Rules are mined live with the project's own FP-Growth (itemsets up to 4 items).",
        "no_data": "Cleaned data not found. Run `make data` first.",
        "mining": "Mining rules …",
        "language": "Language",
        "segment": "Segment",
        "min_sup": "Minimum support (min_sup)",
        "min_conf": "Minimum confidence (min_conf)",
        "query": "Item (description or StockCode)",
        "query_ph": "e.g. REGENCY, 85123A, HERB MARKER",
        "side": "Item appears in",
        "sort_by": "Sort by",
        "ascending": "Ascending",
        "top_n": "Show top N",
        "summary": "**{segment}**: {n_inv:,} invoices · min_sup {min_sup:.2%} (≥ {min_cnt} invoices) · min_conf {min_conf:.2f}",
        "no_rules": "No rules for these settings — lower min_sup or min_conf.",
        "m_all": "rules (all)",
        "m_match": "rules matching",
        "m_null": "null-invariant sort",
        "yes": "yes",
        "no": "no",
        "download": "Download CSV",
        "help_title": "How to read the measures",
        "help": (
            "- **Kulczynski** (≈0.5 = neutral) with **Imbalance Ratio** is recommended for sparse retail data (Wu, Chen & Han 2010).\n"
            "- **lift** and **χ²** grow with the number of transactions that contain neither item — they favour rare items.\n"
            "- Rules are directional; symmetric measures (lift, cosine, Kulczynski …) are identical for A→B and B→A.\n"
            "- Product names are the original English descriptions from the dataset."
        ),
    },
    "zh": {
        "page_title": "線上零售 – 關聯規則",
        "title": "線上零售購物籃 – 關聯規則查詢",
        "caption": "資料：UCI Online Retail（2010-12 ～ 2011-12）。規則由本專案自寫的 FP-Growth 即時探勘（項目集最多 4 項）。",
        "no_data": "找不到清理後的資料，請先執行 `make data`。",
        "mining": "正在探勘規則……",
        "language": "語言",
        "segment": "子群",
        "min_sup": "最小支持度（min_sup）",
        "min_conf": "最小信賴度（min_conf）",
        "query": "商品（英文描述或商品代碼）",
        "query_ph": "例如：REGENCY、85123A、HERB MARKER",
        "side": "商品出現在",
        "sort_by": "排序依據",
        "ascending": "由小到大",
        "top_n": "顯示前 N 條",
        "summary": "**{segment}**：{n_inv:,} 張發票 · 最小支持度 {min_sup:.2%}（至少 {min_cnt} 張發票）· 最小信賴度 {min_conf:.2f}",
        "no_rules": "這組設定下沒有任何規則，請降低最小支持度或最小信賴度。",
        "m_all": "規則總數",
        "m_match": "符合查詢的規則",
        "m_null": "排序度量是否 null-invariant",
        "yes": "是",
        "no": "否",
        "download": "下載 CSV",
        "help_title": "如何解讀這些度量",
        "help": (
            "- 在稀疏的零售資料中，建議以 **Kulczynski**（約 0.5 代表中性）搭配 **不平衡比（IR）** 來解讀（Wu, Chen & Han 2010）。\n"
            "- **提升度（lift）** 和 **卡方（χ²）** 會隨「兩個商品都沒買的交易」增加而變大，所以偏好冷門商品。\n"
            "- 規則有方向性；對稱的度量（提升度、餘弦、Kulczynski 等）在 A→B 和 B→A 的值相同。\n"
            "- 商品名稱是資料集原本的英文描述，沒有翻譯。"
        ),
    },
}

SEGMENT_LABELS: dict[str, dict[str, str]] = {
    "en": {"All": "All", "United Kingdom": "United Kingdom", "Overseas": "Overseas", "Normal months": "Normal months", "Festive (Sep-Nov)": "Festive (Sep–Nov)"},
    "zh": {"All": "全部", "United Kingdom": "英國", "Overseas": "海外", "Normal months": "平常月份", "Festive (Sep-Nov)": "節慶季（9～11 月）"},
}

SIDE_LABELS: dict[str, dict[str, str]] = {
    "en": {"either": "either side", "antecedent": "antecedent", "consequent": "consequent"},
    "zh": {"either": "前項或後項", "antecedent": "前項（A）", "consequent": "後項（B）"},
}

MEASURE_LABELS: dict[str, dict[str, str]] = {
    "en": {},
    "zh": {
        "rule": "規則",
        "support": "支持度",
        "confidence": "信賴度",
        "lift": "提升度 lift",
        "leverage": "槓桿度 leverage",
        "conviction": "確信度 conviction",
        "kulczynski": "Kulczynski",
        "imbalance_ratio": "不平衡比 IR",
        "all_confidence": "all_confidence",
        "max_confidence": "max_confidence",
        "cosine": "餘弦 cosine",
        "jaccard": "Jaccard",
        "chi2": "卡方 χ²",
        "chi2_p": "卡方 p 值",
    },
}


def t(lang: str, key: str) -> str:
    return TEXT.get(lang, TEXT["en"])[key]


def label(table: dict[str, dict[str, str]], lang: str, key: str) -> str:
    return table.get(lang, {}).get(key, key)
