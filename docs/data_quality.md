# 資料品質報告

產生方式：`make quality`（`src/bda/quality.py`），表格輸出到 `results/quality_*.csv`。

## 1. 缺漏值（原始資料，`quality_missing_raw.csv`）
| 欄位 | 缺漏列數 | 比例 |
|---|---|---|
| CustomerID | 135,080 | 24.9% |
| Description | 1,454 | 0.27% |
| 其他欄位 | 0 | 0 |

- 描述缺漏的 1,454 列**全部**是 UnitPrice = 0，在「單價 ≤ 0」那一步就被移除了，所以獨立的「缺描述」步驟移除 0 列（見 decisions.md D3）。
- 清理後仍有 CustomerID 缺漏的列，對應 1,371 張發票。保留的理由見 D6。

## 2. 異常值（`quality_outliers.csv`、`quality_top_quantity_lines.csv`）
- 判斷方法：先做 log1p 轉換，再用 IQR×3 判斷。數量和價格都嚴重右偏，用原始尺度判斷會把大半資料都判成異常。
- **Quantity**：中位數 4，第 99 百分位 100，最大 80,995。最大的兩筆（80,995 個 PAPER CRAFT, LITTLE BIRDIE，以及 74,215 個 MEDIUM CERAMIC TOP STORAGE JAR）在原始資料裡都有**數量完全相同的取消單**。數量最大的 15 列中，有 4 列可以找到這種「下單後取消」的配對。這兩張都是單一商品的發票，對規則沒有影響；處理方式見 D5。
- **UnitPrice**：中位數 2.08，最大 649.5；有 178 列是高價異常值（多半是大型家具類商品），屬於合理的高價品。
- **購物籃大小**：用 log 尺度判斷時沒有異常值，重尾是這份資料的本質（見 eda.md §3）。

## 3. 同一代碼對應多種描述（`quality_description_variants.csv`）
- 有 **217** 個 StockCode 對應 2～4 種描述。例如 23196：`LEAVES MAGNETIC  SHOPPING LIST`、`RETO LEAVES…`、`RETRO LEAVES MAGNETIC NOTEPAD`、`VINTAGE LEAF MAGNETIC NOTEPAD`。
- 主要原因是拼字錯誤或修正（RETO/RETRO、DOILEY/DOILY）、多餘的空白，以及改名。
- 處理方式：顯示名稱用該代碼最常出現的描述（`transactions.item_descriptions`）。

## 4. 同一描述對應多個代碼（`quality_code_variants.csv`）
- 有 **135** 種描述對應多個代碼，可以分成兩類：
  - **大小寫變體**：例如 `82613A/82613a`、`84559B/84559b`，是同一個商品。
  - **顏色或款式變體**：例如 `84509B/84509G`（同一個描述，不同顏色），是不同的 SKU。
- 只差大小寫的代碼共有 **218 個**（109 對，`quality_case_collisions.csv`）。轉成大寫後商品數從 3,907 降到 3,798。主分析的處理方式和敏感度分析見 D4。

## 5. 價格離散（`quality_price_dispersion_top50.csv`）
- 有 123 種商品的最高價和最低價相差超過 10 倍，主要是批發和零售的價差、促銷，以及 dotcom 通路加價。這個問題不影響 0/1 購物籃，但如果之後要做「以金額加權」的規則，就需要先處理。

## 6. 發票一致性（`quality_summary.csv`）
| 檢查 | 結果 |
|---|---|
| 同一張發票有多位顧客 | 0 |
| 同一張發票有多個國家 | 0 |
| 同一張發票有多個時間戳 | 42 張（跨到下一分鐘，屬於系統紀錄問題，不影響分析） |
| 同一張發票裡同一商品出現多行 | 2,007 張（分開刷入；轉成 0/1 購物籃時會自動合併） |
| 同一位顧客出現在多個國家 | 8 位（可能是寄送地址不同；第 4 階段以發票上的國家為準） |

## 7. 結論
資料整體可用。主要風險依序是：(1) 大小寫代碼重複，造成支持度被分散；(2) CustomerID 缺漏 25%，影響顧客層級的分析；(3) 批發的大購物籃造成重尾分布。三者都已在 decisions.md 記錄處理方式，並在後續階段做敏感度分析。
