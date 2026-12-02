---
marp: true
theme: default
paginate: true
size: 16:9
style: |
  section { font-family: "Noto Sans CJK TC", "Noto Sans CJK JP", sans-serif; font-size: 24px; }
  h1 { font-size: 40px; color: #1e3a8a; }
  h2 { font-size: 32px; color: #1e3a8a; }
  table { font-size: 18px; }
  img[alt~="center"] { display: block; margin: 0 auto; }
  .small { font-size: 18px; }
---

# 線上零售購物籃分析
### 頻繁項目集演算法、null-invariant 度量與規則穩定性

UCI Online Retail（2010-12 ～ 2011-12）
對照組實作報告

---

## 研究問題

- **RQ1** 哪些商品組合構成強且有意義的關聯？度量的選擇會改變結論嗎？
- **RQ2** 規則在不同客群和不同時間是否穩定？拿來做推薦有用嗎？
- **RQ3** Apriori、FP-Growth、Eclat 的效能差異和原因是什麼？

<span class="small">（提案原文沒有提供，研究問題是依各階段的工作內容推定的，見 decisions.md D0）</span>

---

## 資料與清理

| 步驟 | 剩下的列數 | 發票數 | 商品數 |
|---|---|---|---|
| 原始 | 541,909 | 25,900 | 4,070 |
| 移除取消單、調整單 | 532,618 | 22,061 | 4,058 |
| 移除數量 ≤ 0、單價 ≤ 0 | 530,103 | 19,959 | 3,921 |
| 移除非商品代碼（郵資、手續費等 12 種代碼和禮券） | 527,758 | 19,773 | 3,907 |
| 移除重複列 | **522,537** | **19,773** | **3,907** |

和提案的預期值（19,773 / 3,907 / 平均 26）**完全一致**

---

## 資料特性：英國主導、季節性、重尾

![w:540](figures/eda_monthly.png) ![w:540](figures/eda_basket_size.png)

- 英國佔 90.5%；11 月的發票數是 1 月的 2.5 倍
- 購物籃大小：中位數 15，最大 1,108（批發商）
- 商品長尾：Gini 0.63，只有 36 項商品的支持度 ≥ 5%

---

## 自寫三種演算法：和 mlxtend 完全一致

- **Apriori**：前綴合併產生候選，用 **bitset 交集**計數，不用 hash tree
- **FP-Growth**：FP-tree、條件式模式基底、單一路徑最佳化
- **Eclat**：垂直 tidset 和 diffset，依支持度遞增排序
- 5% / 2% / 1% / 0.5%：項目集和次數**逐項比對，0 差異**
- 驗證：hypothesis 屬性測試（和暴力枚舉比對）、Han 教科書的例子

| min_sup | 5% | 2% | 1% | 0.5% | 0.3% | 0.2% |
|---|---|---|---|---|---|---|
| 頻繁項目集 | 36 | 389 | 2,007 | 17,080 | 174,563 | **7,873,148** |
| closed 的比例 | 100% | 100% | 100% | 100% | 97% | 46% |

---

## 規則：強規則 ＝ 同一系列的不同款式

![w:620](figures/rules_network.png)

min_sup 1%、conf ≥ 0.5 → 956 條規則
HERB MARKER、REGENCY 茶具、聖誕木飾、JUMBO/LUNCH BAG……

---

## 為什麼 lift 在這裡會誤導？

- conf ≥ 0.5 時，**lift ≥ 0.5 / P(B) ≥ 4.5** 是數學上的必然
- → 「強但 lift ≈ 1」的規則不存在，需要提防的是**不平衡**
- 956 條規則在 Bonferroni 和 BH 校正後**全部顯著**，顯著性沒有區辨力

![w:900](figures/rules_null_invariance.png)

加入 100 倍的空交易：lift 放大 101 倍、χ² 放大約 100 倍；**Kulc、cosine、all/max_conf、IR 不變**

---

## 換一種度量，就得到完全不同的「最佳規則」

![w:820](figures/rules_ranking_heatmap.png)

- support/leverage 和 lift/cosine 的 Top-20：**重疊 0%**
- 建議：用 **Kulczynski 加上 IR** 解讀（Wu, Chen & Han 2010）

---

## 分群：英國和海外幾乎是兩個市場

| 比較（1%） | 規則 A / B | 共同 | Jaccard |
|---|---|---|---|
| 英國 / 海外 | 1,231 / 4,048 | 201 | **0.04** |
| 平常月份 / 節慶季 | 1,593 / 2,774 | 473 | **0.12** |

- 獨有規則中有 80～90% 的支持度差異經 BH 校正後**仍然顯著**
- 海外：兒童餐具、零食盒、OK 繃鐵盒（支持度是英國的 6～8 倍）
- 節慶季：北歐風木製聖誕吊飾（lift 12～13）

---

## 時間穩定性：關係穩定，頻率不穩定

![w:380](figures/stability_holdout.png) ![w:700](figures/stability_monthly.png)

- 前 9 個月探勘、後 4 個月驗證：**confidence 維持 91%，support 只維持 35%**
- 逐月：58% 的規則只出現在一個月；confidence 急降 ≈ **缺貨訊號**

---

## 推薦評估（時間切分 + 留一法，6,897 個案例）

| 模型 | hit@1 | hit@10 |
|---|---|---|
| 熱門商品 | 0.4% | 3.2% |
| 商品共現 | 3.8% | 13.5% |
| 規則 0.3%，**lift** | 4.5% | 15.9% |
| 規則 0.3%，**Kulczynski** + 補位 | **6.7%** | **20.7%** |

- 是熱門商品基準的 **6.5 倍**（McNemar p < 10⁻⁹⁷）
- **lift 最差**：偏好冷門商品，這是 null-invariance 理論在推薦上的驗證

---

## RFM：誰在買什麼

![w:900](figures/rfm_segments.png)

- Champions（22% 的顧客）貢獻 **67%** 的營收
- Potential（新客）＝ 聖誕禮品客；At risk ＝ 偏好春夏商品的季節客

---

## 效能（RQ3）

![w:1050](figures/benchmark_minsup.png)

- min_sup ≤ 2%：**Eclat 一直最快**（比 Apriori 快 1.0～2.0 倍、比 FP-Growth 快 2～5 倍）；mlxtend apriori 在 0.2% **逾時**
- FP-tree 的壓縮率只有約 **1.1**：稀疏資料幾乎沒有共用前綴 → FP-Growth 的優勢沒有出現
- 0.25% → 0.2%：項目集暴增 **11.7 倍**（787 萬個），瓶頸是輸出爆炸

---

## 結論

1. **RQ1**：強關聯 ＝ 同一系列成套採購；lift 和 χ² 被 null transaction 主導，建議用 **Kulc 加上 IR**
2. **RQ2**：規則因客群和季節而異，但 confidence 穩定；做推薦時 **Kulczynski > confidence > lift**
3. **RQ3**：稀疏資料上 **bitset 垂直方法（Eclat）最快**；FP-tree 幾乎沒有壓縮；極低門檻的瓶頸是超大發票造成的輸出爆炸

**商業建議**：系列補齊提示、同系列套組、海外兒童套組、節慶季陳列、用規則監控缺貨

---

## 限制與重現方式

- 提案原文缺失；時間和季節混淆；超大發票會主導小樣本
- 推薦評估是「同一張發票內的補齊」，不是「預測下一次購買」

```bash
make all          # 下載 → 清理 → 探勘 → 規則 → 分群 → 效能 → 測試
make demo         # Streamlit 互動查詢
```

程式：`src/bda/` ・ 文件：`docs/` ・ 報告：`REPORT.md`
