# 決策紀錄（Decision Log）

每一條都寫明「決策、理由、影響、替代方案」。編號固定，後續階段持續追加。

## 第 1 階段：資料與清理

### D1 資料來源與版本
- **決策**：使用 UCI Machine Learning Repository 的官方 zip：<https://archive.ics.uci.edu/static/public/352/online+retail.zip>（內含 `Online Retail.xlsx`，541,909 列）。下載日期是 2026-12-02，zip 的 sha256 是 `f5385cbb54bbebf7196389109c6b0621faab0c304e3702548165e71c84aede8b`，寫在 `src/bda/config.py`。`make data` 每次都會驗證雜湊。
- **理由**：這是提案指定的版本。Online Retail II（2009–2011，約 106 萬列）的期間和欄位名稱都不同，不能混用。
- **引用**：Chen, D., Sain, S. L., & Guo, K. (2012). Data mining for the online retail industry. *Journal of Database Marketing & Customer Strategy Management*, 19(3), 197–208.

### D2 讀檔型別
- **決策**：讀檔時把 `InvoiceNo`、`StockCode` 強制當成字串，並去掉前後空白。
- **理由**：pandas 預設會把純數字代碼讀成 int，讓 `85123A` 和 `85123` 變成不同型別；用字串比對 `C` 開頭的發票號碼也比較安全。

### D3 清理順序與非商品代碼
清理流程依序如下（`src/bda/cleaning.py`）。每一步剩下的列數、發票數、商品數、顧客數和平均購物籃大小都寫在 `results/cleaning_steps.csv`。

| 步驟 | 規則 | 理由 |
|---|---|---|
| cancellations | 移除 InvoiceNo 以 `C` 開頭的列 | 退貨或取消，不代表購買行為 |
| adjustments | 移除 InvoiceNo 以 `A` 開頭的列（3 列，"Adjust bad debt"） | 會計調整，不是交易 |
| quantity_le_0 | 移除 Quantity ≤ 0 | 庫存損耗、標記為 damaged/lost 的列 |
| unitprice_le_0 | 移除 UnitPrice ≤ 0 | 贈品、庫存調整；缺少描述的列都在這一步被移除 |
| non_product | 移除非商品代碼（完整清單如下） | 這些不是顧客選購的商品，會產生「郵資 → 任何東西」的假規則 |
| missing_description | 移除描述缺漏或空白的列 | 提案要求。實際移除 0 列，因為描述缺漏的 1,454 列在單價 ≤ 0 那一步已經全部移除（見 data_quality.md） |
| duplicates | 移除完全相同的重複列 | 系統重複匯出；對 0/1 購物籃沒有影響，但會影響數量和金額的統計 |

**非商品代碼完整清單**（`config.NON_PRODUCT_CODES` 加上前綴 `gift_`）：

| 代碼 | 描述 | 原始列數 |
|---|---|---|
| POST | POSTAGE | 1,256 |
| DOT | DOTCOM POSTAGE | 710 |
| M / m | Manual | 571 / 1 |
| C2 | CARRIAGE | 144 |
| D | Discount | 77 |
| S | SAMPLES | 63 |
| BANK CHARGES | Bank Charges | 37 |
| AMAZONFEE | AMAZON FEE | 34 |
| CRUK | CRUK Commission | 16 |
| B | Adjust bad debt | 3 |
| PADS | PADS TO MATCH ALL CUSHIONS（單價 0.001，是記帳用的佔位代碼） | 4 |
| gift_0001_* | Dotcomgiftshop Gift Voucher £10–£50 | 34 |

- **刻意保留**：`DCGS*`（dotcom 通路的真實商品，例如 BOYS PARTY BAG、BOXED GLASS ASHTRAY）和一般的 5 位數代碼加字母後綴。
- **驗證**：清理後是 **19,773 張發票、3,907 種商品、平均每張 26.16 種不同商品**，和提案的預期值完全一致（測試 `test_real_data_matches_proposal`）。

### D4 「商品」用 StockCode 定義，不用 Description
- **決策**：商品的識別鍵是 `StockCode`（區分大小寫，保持原樣）；顯示名稱用該代碼最常出現的描述。
- **理由**：(a) 和提案的 3,907 一致；(b) 有 217 個代碼對應多種描述，多半是拼字修正（例如 DOILEY/DOILY），改用描述當鍵反而會拆散同一個商品。
- **已知問題**：有 218 個代碼只差大小寫（例如 `85049A`／`85049a`，描述相同），應該是同一個商品。全部轉成大寫後會剩 3,798 種商品，平均購物籃大小幾乎不變（26.161 → 26.161）。主分析維持原樣，以便和提案及對照組比較；第 3 階段會做「大小寫正規化」的敏感度分析，量化它對規則的影響（見 D-後續）。
- **替代方案**：用描述正規化後的字串（去標點、去多餘空白）當鍵。缺點是會把顏色變體（`84509B`/`84509G` 都叫 SET OF 4 FAIRY CAKE PLACEMATS）合併成同一個商品。

### D5 大量訂購與「買了又取消」
- **決策**：保留數量極大的列（最大的是 80,995 個 PAPER CRAFT, LITTLE BIRDIE）。這些列在原始資料裡有對應的取消單，但清理時不去配對刪除。
- **理由**：購物籃分析只看「有沒有買」，數量不影響支持度。這兩張極端訂單都是單一商品發票，不會產生任何規則。配對刪除需要用（顧客、商品、數量）模糊比對，誤刪風險比好處大。
- **影響**：只影響 EDA 的營收和數量統計，已在 eda.md 註明。

### D6 沒有 CustomerID 的發票
- **決策**：購物籃分析保留這些發票（共 1,371 張）；RFM 和以顧客為單位的分析（第 4 階段）才排除。
- **理由**：發票本身就是完整的交易，有沒有顧客編號不影響共同購買的關係。

### D7 大型購物籃（批發訂單）
- **決策**：主分析不截斷大購物籃（最大 1,108 種商品，第 99 百分位是 218）。
- **理由**：這家店主要客戶是批發商，大購物籃是真實行為。截斷門檻沒有客觀依據。
- **影響**：大購物籃會增加共同出現的次數，也會讓 Apriori 的候選集計數變慢。第 5 階段的效能分析會討論這一點。

### D8 隨機性
- 全專案的 seed 是 `config.SEED = 42`，Makefile 也設定 `PYTHONHASHSEED=42`。

## 第 2 階段：頻繁項目集演算法

### D9 Apriori 的支持度計數：bitset 交集
- **決策**：用垂直 bitset（Python 整數）做 AND 加上 popcount，並快取每個前綴的 bitset。不使用 hash tree。
- **理由**：本資料的購物籃大小是重尾分布（最大 1,108 項）。hash tree 的成本和 Σ C(|t|, k) 成正比，會被少數大購物籃主宰；bitset 的成本只和候選數 × n/64 有關。詳見 algorithms.md §1。
- **替代方案**：hash tree，或 numpy 的布林矩陣乘法。前者理由如上；後者在 k ≥ 3 時必須把候選展開成矩陣，記憶體會爆。

### D10 Eclat 的預設表示法：tidset
- **決策**：主流程使用 tidset，diffset 保留為選項（`mode="diffset"`），兩者都納入正確性驗證和效能實驗。
- **理由**：本資料稀疏，diffset 比 tidset 大，實測比較慢。

### D11 正確性比對的範圍
- **決策**：逐項比對（項目集與整數次數）只在提案指定的 5%、2%、1%、0.5% 四個門檻進行。0.3%、0.2% 只計算壓縮率（用 Eclat）。
- **理由**：0.2% 時有 787 萬個頻繁項目集，mlxtend apriori 的記憶體需求會超過合理範圍。這兩個門檻的正確性仍由 (a) 屬性測試和 (b) 第 5 階段三種自寫演算法之間的結果數量比對來支持。

### D12 比對的嚴格程度
- **決策**：比對 mlxtend 時，把它的浮點支持度乘以 n 換回整數，先確認誤差是 0，再比對整數。
- **理由**：直接比較浮點數，可能會因為 1/n 的表示誤差而誤判不一致；換成整數後，「完全一致」才有明確的定義。

## 第 3 階段：關聯規則與興趣度量

### D13 主設定 min_sup = 1%、min_conf = 0.5
- **理由**：5% 時沒有任何規則；2% 只有 61 條，而且只涵蓋 47 種商品；0.5% 有 23,149 條，數量太多，無法逐條解讀，排名比較也會被大量同質規則淹沒。1% 的 956 條規則涵蓋 195 種商品，而且有長度 2～5 的規則。
- **敏感度**：conf 0.3/0.7 和 min_sup 2%/0.5% 的完整結果都在 `results/rules_sensitivity.csv`。0.5% 的規則另外存成 `results/rules_minsup_0.005.csv.gz`，供 demo 和延伸分析使用。

### D14 χ² 不做連續性校正
- **理由**：和 Han 教科書的定義一致，也可以直接驗證教科書的數值。本資料每一格的期望次數都遠大於 5，Yates 校正幾乎沒有影響。

### D15 多重檢定的假設數 m = 由頻繁項目集可以形成的所有規則
- **理由**：信賴度門檻是看過資料後才做的篩選，如果只用通過門檻的規則數當 m，會低估檢定次數。這個 m 仍然沒有涵蓋「頻繁項目集篩選」本身造成的選擇偏誤；要完全處理需要 holdout 驗證（Webb 2007），這部分在第 4 階段的時間切分中處理。

### D16 「強但無趣」的操作型定義
- **決策**：因為 conf ≥ 0.5 時 lift ≥ 4.5 是數學上的必然，「lift ≈ 1」的規則不存在。所以改用「support 在前 25%、conf ≥ 0.6，並以 min(|log lift| 正規化值, |Kulc − 0.5| / 0.5) 最小者排序」，而且每個 consequent 只取一條，避免 5 個案例都是同一個模式。

### D17 conviction = ∞ 的處理
- **決策**：conf = 1 時 conviction 定義為 ∞。排名時視為最大值，計算相關係數時視為缺漏值。
