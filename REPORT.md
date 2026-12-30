# 線上零售購物籃分析：頻繁項目集演算法、null-invariant 興趣度量與規則的穩定性

*對照組實作報告 — UCI Online Retail 資料集*

## 摘要

本研究以 UCI Online Retail 資料集（英國一家線上禮品批發零售商在 2010-12 到 2011-12 的 541,909 筆交易明細）進行購物籃分析。清理後得到 19,773 張發票、3,907 種商品，和提案的預期值完全一致。我們自行實作 Apriori（bitset 計數）、FP-Growth 與 Eclat（tidset/diffset），在 5%、2%、1%、0.5% 四個支持度門檻下，三者的結果都和 mlxtend 逐項完全一致，並通過以 hypothesis 產生隨機資料的屬性測試。在 min_sup = 1%、min_conf = 0.5 的主設定下產生 956 條規則，並計算 12 種興趣度量。主要發現如下：(1) 在這份稀疏資料中，conf ≥ 0.5 的規則在數學上必然有 lift ≥ 4.5，所以教科書中「強但 lift ≈ 1」的規則不存在。真正需要辨識的是**不平衡**的規則（Kulczynski ≈ 0.5、IR 高）。(2) null-transaction 實驗顯示，加入 100 倍的空交易後 lift 放大 101 倍、χ² 放大約 100～120 倍，而 6 種 null-invariant 度量完全不變。不同度量的 Top-20 規則可能完全不重疊。(3) 規則在不同客群間差異很大：英國和海外規則集合的 Jaccard 只有 0.04。在時間上，confidence 穩定（91% 的規則在後 4 個月維持門檻），support 不穩定（35%）。(4) 用規則做推薦時，以 Kulczynski 排序、min_sup = 0.3% 的模型，hit@10 達到 20.7%，是熱門商品基準（3.2%）的 6.5 倍，也比商品共現基準（13.5%）高；用 lift 排序反而最差，和 null-invariance 的理論一致。(5) 效能方面，在 min_sup ≤ 2% 的所有門檻，自寫的 Eclat（垂直 bitset）都是最快的，比用 bitset 計數的 Apriori 快 1.0～2.0 倍，比 FP-Growth 快 2～5 倍。FP-tree 在這份稀疏資料上幾乎沒有壓縮效果（壓縮率約 1.1），所以 FP-Growth 的優勢沒有出現；mlxtend 的 apriori 在 0.2% 逾時。門檻從 0.25% 降到 0.2% 時，項目集數量暴增 11.7 倍，成為所有演算法的共同瓶頸。

**關鍵字**：關聯規則、FP-Growth、Eclat、Kulczynski、null-invariance、推薦系統、購物籃分析

---

## 1. 動機與研究問題

購物籃分析是零售業最早、也最常用的資料探勘應用之一，可以用來設計組合促銷、商品陳列和推薦系統。不過，實務上常遇到三個問題：
1. **規則的「有趣程度」很難判斷**。support/confidence 架構會產生大量顯而易見或誤導的規則；lift、χ² 等常用度量在零售資料中會被「兩個商品都沒買」的交易（null transactions）主導（Tan et al. 2002；Wu et al. 2010）。
2. **規則不一定能推廣**。不同客群、不同季節的購買模式可能不同，而且有統計意義不代表有商業價值。
3. **演算法的選擇**。Apriori、FP-Growth、Eclat 的相對效能取決於資料的稀疏程度和門檻（FIMI'03；Goethals & Zaki 2004），在真實零售資料上的表現需要實際驗證（Zheng et al. 2001）。

因為提案原文沒有提供，本研究依照各階段的工作內容推定三個研究問題（見 docs/decisions.md D0）：

- **RQ1**：哪些商品組合構成強且有意義的共同購買關係？用不同的興趣度量評估時，結論會有什麼不同？
- **RQ2**：這些規則在不同客群和不同時間是否穩定？用來推薦商品的效果如何？
- **RQ3**：Apriori、FP-Growth、Eclat 在這份資料上的效能差異是什麼？原因是什麼？

## 2. 資料

### 2.1 來源與清理
資料來自 UCI Machine Learning Repository（資料集：Chen 2015；原始研究：Chen, Sain & Guo 2012），共 541,909 列、8 個欄位。下載的 zip 以 sha256 驗證（D1）。清理流程依序移除：取消單（`C` 開頭，9,288 列）、會計調整（`A` 開頭，3 列）、數量 ≤ 0（1,336 列）、單價 ≤ 0（1,179 列）、非商品代碼（郵資、手續費、折扣、禮券等 12 種代碼加上 `gift_` 前綴，2,345 列）、缺少描述（0 列，因為缺描述的列在單價 ≤ 0 那一步已經全部移除）、完全重複的列（5,221 列）。最後剩下 522,537 列，**19,773 張發票、3,907 種商品、平均每張發票 26.16 種商品**，和提案的預期值完全一致（`results/cleaning_steps.csv`；D3）。

### 2.2 資料特性（docs/eda.md）
- **英國主導**：英國佔 90.5% 的發票，其餘 37 個國家合計 1,872 張（圖 1）。
- **季節性強**：2011 年 9～11 月的發票數明顯上升，11 月是 1 月的 2.5 倍（圖 2）。
- **購物籃大小重尾**：平均數 26.2，中位數 15，第 99 百分位 218，最大 1,108（圖 3）。這是批發商的大量採購。全期有 114 張超過 300 項的發票，其中 102 張沒有 CustomerID。
- **商品長尾**：只有 36 種商品的支持度 ≥ 5%，829 種 ≥ 1%；出現次數的 Gini 係數是 0.628（圖 4）。
- **顧客**：4,334 位有 ID 的顧客，34.7% 只買過一次。

![圖 1 各國發票數](figures/eda_countries.png)
![圖 2 月份趨勢](figures/eda_monthly.png)
![圖 3 購物籃大小分布](figures/eda_basket_size.png)
![圖 4 商品熱門度](figures/eda_item_popularity.png)

### 2.3 資料品質（docs/data_quality.md）
主要問題有三個：CustomerID 缺漏 24.9%；有 217 個代碼對應多種描述，多半是拼字修正；有 218 個代碼只差大小寫（例如 `85049A`/`85049a`）。大小寫問題的敏感度分析顯示，主要規則集合的 Jaccard 是 0.992，影響可以忽略（D4）。

## 3. 方法

### 3.1 頻繁項目集演算法（docs/algorithms.md）
關聯規則問題由 Agrawal et al. (1993) 提出。本研究實作的演算法與出處如下。
- **Apriori**（Agrawal & Srikant 1994）：F_{k-1} × F_{k-1} 前綴合併產生候選，用反單調性剪枝。支持度用**垂直 bitset 交集**計數（Python 任意精度整數的 AND 加 popcount），並快取前綴的 bitset，所以每個候選只需要一次 AND（D9）。
- **FP-Growth**（Han et al. 2000）：依全域次數遞減排序後建立 FP-tree，用 header table 和 node-link 收集條件式模式基底，遞迴探勘，並做單一路徑最佳化。
- **Eclat**（Zaki 2000）：垂直 tidset，以前綴等價類深度優先搜尋，商品依支持度遞增排序；另外實作 diffset（dEclat，Zaki & Gouda 2003）版本（D10）。
- **closed/maximal**（closed 項目集：Pasquier et al. 1999）：只需要檢查直接超集（由反單調性保證），時間複雜度 O(Σ|X|)。
- **正確性**：門檻判斷和 mlxtend（Raschka 2018）使用相同的浮點比較（`min_count_for`）。比對 mlxtend 時，先把支持度換回整數次數再逐項比較（D12）。

### 3.2 規則與興趣度量（docs/rules.md）
從頻繁項目集產生所有 conf ≥ min_conf 的規則，consequent 依信賴度反單調性逐層擴充。每條規則計算 12 種度量（定義參考 Han et al. 2011；Wu et al. 2010）：support、confidence、lift、leverage、conviction（Brin et al. 1997）、χ²（附 p 值）、all_confidence、max_confidence、Kulczynski、cosine、Imbalance Ratio、Jaccard。p 值用 Bonferroni 和 Benjamini–Hochberg（Benjamini & Hochberg 1995）校正，假設數 m 取「從頻繁項目集可形成的所有規則」（參考 Webb 2007；D15）。排名差異用 Kendall τ-b 和 Top-20 重疊率衡量。

### 3.3 分群、穩定性與推薦（docs/segments.md）
- **分群**：英國／海外、平常月份／節慶季（9～11 月）、RFM 五群。用相同的 min_sup 分別探勘，比較規則集合的 Jaccard。對「只在某群出現」的規則，用兩比例 z 檢定加上 BH 校正，區分真實差異和門檻雜訊（D18）。
- **時間穩定性**：以前 9 個月（2010-12～2011-08）探勘，在後 4 個月驗證；另外逐月探勘。逐月探勘時排除大於第 99 百分位的大購物籃，避免小樣本被少數超大發票主導（D19）。
- **推薦評估**：規則只用訓練期產生，在測試期的 6,897 張發票上做留一法（固定 seed；評估方式參考 Sarwar et al. 2000）。指標是 hit@K 和 precision@K（K = 1, 3, 5, 10），附 bootstrap 95% 信賴區間，並用 McNemar 檢定和熱門商品基準做配對比較。比較的對象有熱門商品（Cremonesi et al. 2010）、商品共現，以及以 confidence、lift、Kulczynski 排序的規則推薦（D20）。

### 3.4 效能實驗（docs/performance.md）
min_sup 從 5% 降到 0.2%，共 11 個點。5 種實作（3 種自寫，加上 mlxtend 的 apriori 和 fpgrowth）在每個設定各重複 5 次，每次都在獨立的子行程中執行。記錄時間（平均 ± 標準差）、峰值 RSS 增量（背景執行緒每 5 ms 取樣）和 tracemalloc 峰值（另外執行一次，避免干擾計時），逾時上限 600 秒。擴展性實驗抽樣 10%～100% 的交易（seed = 42），在 min_sup = 1% 和 0.5% 下進行。

## 4. 結果

### 4.1 頻繁項目集與正確性
| min_sup | 頻繁項目集 | closed | maximal | 最長 |
|---|---|---|---|---|
| 5% | 36 | 36 | 36 | 1 |
| 2% | 389 | 389 | 321 | 3 |
| 1% | 2,007 | 2,007 | 1,445 | 5 |
| 0.5% | 17,080 | 17,080 | 11,099 | 6 |
| 0.3% | 174,563 | 169,041 | 90,226 | 10 |
| 0.2% | 7,873,148 | 3,597,702 | 1,355,380 | 16 |

- 在 5%～0.5% 四個門檻下，自寫的 Apriori、FP-Growth、Eclat（tidset 和 diffset）和 mlxtend 的 apriori、fpgrowth **完全一致**：沒有多出或缺少任何項目集，次數也全部相同（`results/mining_equivalence.csv`）。
- min_sup ≥ 0.5% 時，所有頻繁項目集都是 closed（已用閉包計算獨立驗證）。門檻降到 0.3% 以下，項目集數量從 17 萬暴增到 787 萬（45 倍），closed 和 maximal 的壓縮效果才變得明顯。原因是少數超大購物籃的大量組合開始變成「頻繁」（圖 5）。
- **5% 門檻下沒有任何長度 ≥ 2 的項目集**，所以也沒有規則。

![圖 5 項目集數量與長度](figures/mining_itemsets.png)

### 4.2 規則與興趣度量（RQ1）
- **規則數量**：min_sup = 1% 時，conf ≥ 0.3/0.5/0.7 分別產生 1,937/956/287 條規則（圖 6）。主設定的 956 條規則中，最強的是 HERB MARKER（5 種香草標籤）系列，lift 最高 78.8、Kulczynski 0.90；其次是 REGENCY 茶具、SET OF 3 WOODEN 聖誕裝飾、JUMBO BAG 和 LUNCH BAG 系列（圖 7 網路圖）。**強規則幾乎都是「同一系列的不同款式或顏色」**。
- **統計顯著性沒有區辨力**：956 條規則在 Bonferroni 和 BH 校正後全部顯著，而且全部正相關。即使放寬到 0.5%、不設信賴度門檻的 88,734 條規則，Bonferroni 也只排除 96 條。在 N ≈ 2 萬的稀疏資料中，「頻繁」本身就幾乎保證顯著，所以排序必須靠效果量。
- **不同度量的排名差異很大**（圖 8）：cosine、χ²、Jaccard、all_confidence、Kulczynski、lift 屬於同一群（Kendall τ = 0.56～0.97）；confidence、conviction、max_confidence 是另一群（τ = 0.87～0.94）；support 和 leverage 又是一群（τ = 0.84）。support 系列和 lift 系列的 Top-20 **完全沒有重疊**；IR 的 Top-20 和所有其他度量都不重疊。
- **null-invariance 實驗**（圖 9）：加入 k·N 筆空交易（k 到 100）時，lift 和 N 成正比（放大 101 倍），χ² 放大約 100～120 倍，leverage 趨近 0，conviction 增加 1～12%；all_confidence、max_confidence、Kulczynski、cosine、IR、Jaccard 完全不變。
- **「強但無趣」與「不平衡」規則**：conf ≥ 0.5 時 lift ≥ 0.5 / max P(B) = 4.5，所以 lift ≈ 1 的強規則不存在。我們找到的「強但中性」規則（Kulc ≈ 0.5）都是「冷門商品 → 熱門商品」或同款不同顏色。高 IR 的規則（IR 0.75～0.88）則是「已經買了同系列 3～4 款 → 補上最熱門的那款」，conf 高達 0.8～0.9，但反方向很弱。

![圖 6 信賴度門檻的敏感度](figures/rules_conf_sensitivity.png)
![圖 7 規則網路圖](figures/rules_network.png)
![圖 8 度量排名比較](figures/rules_ranking_heatmap.png)
![圖 9 null-transaction 實驗](figures/rules_null_invariance.png)

### 4.3 分群與穩定性（RQ2）
| 比較（min_sup = 1%） | 規則數 A / B | 共同 | 規則 Jaccard | 獨有規則中支持度差異顯著（BH）的比例 |
|---|---|---|---|---|
| 英國 / 海外 | 1,231 / 4,048 | 201 | 0.040 | 80% / 90% |
| 平常月份 / 節慶季 | 1,593 / 2,774 | 473 | 0.121 | 80% / 89% |

- **海外**的特徵是兒童餐具和便當用品（ROUND SNACK BOXES、PLASTERS IN TIN、CHILDRENS CUTLERY），這些規則在海外的支持度是英國的 6～8 倍。**節慶季**則是北歐風木製聖誕吊飾（lift 12～13）和熱水袋。
- **時間切分**（圖 10）：1% 門檻下，訓練期的 1,419 條規則中，**90.6% 在後 4 個月維持 conf ≥ 0.5，但只有 35.4% 維持 support ≥ 1%**，兩者都維持的是 31.2%；99.9% 仍然正相關。support 下降的原因是新品（294 種新商品佔驗證期銷售的 8.6%）和季節商品分走了比例。
- **逐月探勘**（圖 11）：相鄰月份規則集合的 Jaccard 只有 0.1～0.4，58% 的規則只出現在一個月。不過，最常見的配對規則的 confidence 每月都穩定在 0.5～0.85，只有在 consequent **缺貨**的月份會急降（例如 PINK REGENCY TEACUP 在 2011-01 沒有銷售，GREEN → PINK 的 confidence 變成 0）。
- **RFM**：Champions（22% 的顧客）貢獻 67% 的營收。Potential（新客）和其他群的規則重疊最少（Jaccard ≤ 0.08），特徵商品是聖誕禮品。At risk 群偏好春夏商品，可能是季節性客戶。

![圖 10 時間切分驗證](figures/stability_holdout.png)
![圖 11 逐月規則](figures/stability_monthly.png)

### 4.4 推薦評估（RQ2）
| 模型 | 涵蓋率 | hit@1 | hit@5 | hit@10（95% CI） |
|---|---|---|---|---|
| 熱門商品 | 100% | 0.4% | 1.7% | 3.2%（2.8–3.6） |
| 商品共現 | 98.4% | 3.8% | 8.9% | 13.5%（12.7–14.3） |
| 規則 1%，confidence | 84.5% | 5.0% | 10.4% | 12.8% |
| 規則 0.3%，lift | 96.1% | 4.5% | 11.7% | 15.9% |
| 規則 0.3%，confidence | 96.1% | 6.2% | 14.3% | 18.8% |
| **規則 0.3%，Kulczynski + 熱門補位** | 100% | **6.7%** | **15.8%** | **20.7%（19.8–21.7）** |

- 規則推薦明顯勝過兩個基準（McNemar p < 10⁻⁹⁷）。降低 min_sup 能同時提高涵蓋率和命中率，這和 Lin et al. (2002) 指出的「固定門檻會限制涵蓋率」相符。
- **用 Kulczynski 排序最好，lift 最差**（同為 0.3% 時差 4.8 個百分點）。lift 偏好冷門的 consequent，這是 null-invariance 理論在推薦應用上的直接驗證（圖 12）。

![圖 12 推薦評估](figures/recommend_hit_precision.png)

### 4.5 效能（RQ3）
| min_sup | 項目集 | Apriori | FP-Growth | Eclat | mlxtend apriori | mlxtend fpgrowth |
|---|---|---|---|---|---|---|
| 2% | 389 | 0.149 | 0.620 | **0.148** | 0.203 | 0.649 |
| 1% | 2,007 | 0.430 | 1.653 | **0.353** | 1.048 | 1.676 |
| 0.5% | 17,080 | 1.420 | 4.212 | **0.997** | 5.160 | 4.436 |
| 0.3% | 174,563 | 4.153 | 13.368 | **2.639** | 35.109 | 13.418 |
| 0.2% | 7,873,148 | 57.1 | 115.1 | **28.4** | 逾時 | 97.1 |

單位是秒（5 次平均，標準差 ≤ 4%）。完整的 11 個門檻見 docs/performance.md。

- **時間**（圖 13）：min_sup ≥ 3% 時，mlxtend apriori 的固定開銷最低，所以最快，但所有實作都只要約 0.1 秒。min_sup ≤ 2% 時，**Eclat 在每個門檻都最快**，領先幅度隨門檻降低而擴大（1.0 → 2.0 倍）。在每個門檻，5 種實作回報的項目集數量都完全相同。
- **記憶體**：Eclat 在 min_sup ≥ 0.4% 時幾乎固定在約 22 MB。Apriori 要保存整層的 bitset，0.2% 時需要約 9 GB；FP-Growth 在 0.2% 時只要 1.2 GB，是極低門檻下最省記憶體的實作。
- **擴展性**（圖 14）：在雙對數座標下，時間對交易數的斜率是 0.44～1.14，沒有超線性的瓶頸。Apriori 類方法呈現次線性，因為小樣本的頻繁項目集反而比較多。
- **結構上的原因**（`benchmark_structure.csv`）：FP-tree 的壓縮率只有 1.10～1.25（每張發票的商品組合差異很大，幾乎沒有共用前綴）；Apriori 的候選命中率只有 0.2～5%，但 bitset 讓每個候選只需要一次 C 層的 AND 運算，所以仍然很快。

![圖 13 效能比較](figures/benchmark_minsup.png)
![圖 14 擴展性](figures/benchmark_scalability.png)

## 5. 討論

### 5.1 回答研究問題
**RQ1**：這份資料中最強的共同購買關係，幾乎都發生在**同一系列的不同款式或顏色之間**（HERB MARKER、REGENCY 茶具、聖誕木飾、JUMBO/LUNCH/CHARLOTTE BAG）。這反映批發客戶「成套進貨」的行為，而不是傳統超市「啤酒和尿布」式的互補關係。度量的選擇會徹底改變結論：support/leverage 推薦熱門的袋類組合，lift/cosine 推薦冷門但幾乎總是一起買的系列。因為 null transaction 佔絕大多數（任何一對商品都 > 78%），而且 conf ≥ 0.5 時 lift 必然 ≥ 4.5，lift 和 χ² 在這裡主要反映的是「商品有多冷門」。我們建議以 **Kulczynski 加上 IR** 作為主要的解讀工具，這和 Wu et al. (2010) 的建議一致。

**RQ2**：規則**不穩定**，但不穩定的是「頻率」而不是「關係」。不同客群和不同季節的規則集合重疊率很低（Jaccard 0.04～0.24），其中 80～90% 的差異在統計上是真實的。但在時間上，confidence 比 support 穩定得多（91% 對 35%），而且幾乎所有規則都維持正相關。實務上應該用 confidence 或 Kulczynski 判斷規則是否失效，並且每季依季節重新設定 support 門檻。作為推薦器，規則推薦的 hit@10 是熱門商品基準的 6.5 倍；用 null-invariant 的 Kulczynski 排序，比 lift 好 30%。

**RQ3**：在稀疏的零售資料上，**垂直 bitset 方法最快**：Eclat 在 min_sup ≤ 2% 的每個門檻都是第一，用 bitset 計數的 Apriori 緊跟在後。FP-Growth 的理論優勢來自前綴共用帶來的壓縮，但這份資料的 FP-tree 幾乎沒有壓縮（壓縮率約 1.1），所以 FP-Growth 反而付出了建樹的開銷，在純 Python 下慢 2～5 倍。不過 FP-Growth 的記憶體不隨輸出的項目集數量暴增，在極低門檻時是最省記憶體的選擇。mlxtend 的 apriori 每個候選的成本和交易數成正比，候選數暴增後就逾時。最後，0.2% 以下的瓶頸不是演算法，而是**輸出爆炸**（項目集暴增 11.7 倍）：這來自少數超大發票。實務上應該先處理這些發票，或改用 closed 或 maximal 項目集，而不是只換演算法。這個結論和 FIMI'03 的觀察一致：沒有一種演算法在所有情況下都最快，資料的稀疏程度和實作細節（bitset、記憶體配置）決定了排名。

### 5.2 商業建議
1. **「一起買」推薦**：用 min_sup 0.3～0.5% 的規則，以 Kulczynski 排序，找不到規則時用商品共現補位。
2. **系列補齊提示**：當購物籃中有同系列的 3～4 款商品時，提示最熱門的那一款（高 IR 規則，conf 0.8～0.9）。
3. **促銷套組**：網路圖的連通分量（HERB MARKER 5 種、SET OF 3 WOODEN 聖誕裝飾 4 種、POPPY'S PLAYHOUSE 等）直接對應到可以組成套組的商品。
4. **市場別選品**：海外網站主打兒童餐具和便當用品套組；節慶季前把北歐風木飾一起陳列並一起補貨。
5. **缺貨監控**：核心規則的 confidence 突然下降，通常代表 consequent 商品缺貨，可以當作庫存警示。

## 6. 限制
1. **提案原文缺失**：研究問題是推定的（D0）。
2. **時間和季節混淆**：驗證期剛好是節慶季，而且資料只有 13 個月，無法分開這兩種效應。
3. **大購物籃**：少數超大發票（多數沒有 CustomerID）在小樣本中會主導探勘結果。主分析保留這些發票，逐月分析則排除它們（D7、D19），兩種結果都有記錄。
4. **統計檢定的前提**：同一位顧客的多張發票並不獨立，而且頻繁項目集的篩選本身就是看過資料後的選擇。時間切分驗證可以部分處理這個問題。
5. **推薦評估是「同一張發票內的補齊」**，不是「預測下一次購買」。
6. **效能數字**來自純 Python 實作和單一機器，絕對時間只能在相同環境下比較；不同演算法的相對排序和成長趨勢比較有參考價值。
7. 第 0 階段的文獻調查和各階段的外部審查（gemini-vertex）在撰寫時還沒有收到回覆，見 docs/review-log.md。

## 參考文獻
- Agrawal, R., Imieliński, T., & Swami, A. (1993). Mining association rules between sets of items in large databases. *SIGMOD*, 207–216. <https://doi.org/10.1145/170035.170072>
- Agrawal, R., & Srikant, R. (1994). Fast algorithms for mining association rules. *VLDB*, 487–499. <https://vldb.org/conf/1994/P487.PDF>
- Benjamini, Y., & Hochberg, Y. (1995). Controlling the false discovery rate: a practical and powerful approach to multiple testing. *JRSS-B*, 57(1), 289–300. <https://doi.org/10.1111/j.2517-6161.1995.tb02031.x>
- Brin, S., Motwani, R., Ullman, J. D., & Tsur, S. (1997). Dynamic itemset counting and implication rules for market basket data. *SIGMOD*, 255–264. <https://doi.org/10.1145/253260.253325>
- Chen, D. (2015). *Online Retail* [Dataset]. UCI Machine Learning Repository. CC BY 4.0. <https://doi.org/10.24432/C5BW33>
- Chen, D., Sain, S. L., & Guo, K. (2012). Data mining for the online retail industry: A case study of RFM model-based customer segmentation using data mining. *Journal of Database Marketing & Customer Strategy Management*, 19(3), 197–208. <https://doi.org/10.1057/dbm.2012.17>
- Cremonesi, P., Koren, Y., & Turrin, R. (2010). Performance of recommender algorithms on top-N recommendation tasks. *RecSys*, 39–46. <https://doi.org/10.1145/1864708.1864721>
- Goethals, B., & Zaki, M. J. (2004). Advances in frequent itemset mining implementations: report on FIMI'03. *SIGKDD Explorations*, 6(1).
- Han, J., Kamber, M., & Pei, J. (2011). *Data Mining: Concepts and Techniques* (3rd ed.), Ch. 6. Morgan Kaufmann.
- Han, J., Pei, J., & Yin, Y. (2000). Mining frequent patterns without candidate generation. *SIGMOD*, 1–12. <https://doi.org/10.1145/342009.335372>
- Lin, W., Alvarez, S. A., & Ruiz, C. (2002). Efficient adaptive-support association rule mining for recommender systems. *DMKD*, 6(1), 83–105. <https://doi.org/10.1023/A:1013284820704>
- Pasquier, N., Bastide, Y., Taouil, R., & Lakhal, L. (1999). Discovering frequent closed itemsets for association rules. *ICDT*.
- Raschka, S. (2018). MLxtend: Providing machine learning and data science utilities and extensions to Python's scientific computing stack. *Journal of Open Source Software*, 3(24), 638. <https://doi.org/10.21105/joss.00638>
- Sarwar, B., Karypis, G., Konstan, J., & Riedl, J. (2000). Analysis of recommendation algorithms for e-commerce. *ACM EC*. <https://doi.org/10.1145/352871.352887>
- Tan, P.-N., Kumar, V., & Srivastava, J. (2002). Selecting the right interestingness measure for association patterns. *KDD*, 32–41. <https://doi.org/10.1145/775047.775053>
- Webb, G. I. (2007). Discovering significant patterns. *Machine Learning*, 68(1). <https://doi.org/10.1007/s10994-007-5006-x>
- Wu, T., Chen, Y., & Han, J. (2010). Re-examination of interestingness measures in pattern mining: a unified framework. *DMKD*, 21(3), 371–397. <https://doi.org/10.1007/s10618-009-0161-2>
- Zaki, M. J. (2000). Scalable algorithms for association mining. *IEEE TKDE*, 12(3), 372–390. <https://doi.org/10.1109/69.846291>
- Zaki, M. J., & Gouda, K. (2003). Fast vertical mining using diffsets. *KDD*. <https://doi.org/10.1145/956750.956788>
- Zheng, Z., Kohavi, R., & Mason, L. (2001). Real world performance of association rule algorithms. *KDD*, 401–406. <https://doi.org/10.1145/502512.502572>
