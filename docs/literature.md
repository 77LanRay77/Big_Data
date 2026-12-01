# 文獻與方法調查（第 0 階段）

> **狀態**：本文件的初稿由 lead 依照已知的經典文獻撰寫。第 0 階段原本要請 gemini-vertex 調查，但截至撰寫時還沒有收到它的回覆。收到 gemini-vertex 的調查結果和來源網址後，會補充在 §5，並在 docs/review-log.md 記錄採納了哪些內容。§3（使用 UCI Online Retail 的研究）目前只列出可以確定的原始論文，其他研究等 gemini-vertex 補充。

## 1. 興趣度量與 null-invariance

### 1.1 核心文獻
- **Tan, Kumar & Srivastava (2002)**，*Selecting the right interestingness measure for association patterns*，KDD 2002；期刊擴充版發表於 *Information Systems* 29(4), 2004。<https://doi.org/10.1145/775047.775053>
  - 比較 21 種度量，提出好度量應該滿足的性質，例如對稱性、**null addition invariance**（加入兩個商品都沒有的交易時，值不應該改變）、row/column scaling invariance。
  - 證明不同度量對同一組規則的排名可能差異很大，所以要依應用需求挑選度量。他們的建議是：先依性質篩選，再用專家排序檢查各度量的一致性。
- **Wu, Chen & Han (2010)**，*Re-examination of interestingness measures in pattern mining: a unified framework*，*Data Mining and Knowledge Discovery* 21(3), 371–397。<https://doi.org/10.1007/s10618-009-0161-2>
  - 把 all_confidence、max_confidence、Kulczynski、cosine 統一寫成「兩個條件機率的廣義平均」：分別是最小值、最大值、算術平均、幾何平均。這幾個度量都是 null-invariant。
  - 指出在大型交易資料庫中，null transaction 通常佔絕大多數，所以 lift 和 χ² 會失準。
  - 建議用 **Kulczynski 搭配 Imbalance Ratio（IR）**：Kulc 衡量關聯程度，IR 衡量兩個方向的不平衡程度。Kulc ≈ 0.5 而 IR 很高時，代表「不平衡」，不應該當作強關聯。
- **Han, Kamber & Pei (2011)**，*Data Mining: Concepts and Techniques*（第 3 版）第 6 章 §6.3 "Which Patterns Are Interesting?—Pattern Evaluation Methods"。
  - 用 game/video 的例子說明「強規則不一定有趣」：support 和 confidence 都高，但 lift < 1，其實是負相關。
  - 表 6.9 用 milk/coffee 的六個資料集 D1–D6 比較 χ²、lift、all_conf、max_conf、Kulc、cosine，並總結：**在 null transaction 很多的情況下，Kulc 搭配 IR 是較好的組合**。本專案用 D1、D3、D4 寫成單元測試。

### 1.2 其他度量的出處
- leverage：Piatetsky-Shapiro (1991), *Discovery, analysis, and presentation of strong rules*。
- conviction：Brin, Motwani, Ullman & Tsur (1997), *Dynamic itemset counting and implication rules for market basket data*，SIGMOD。<https://doi.org/10.1145/253260.253325>
- χ² 用於關聯：Brin, Motwani & Silverstein (1997), *Beyond market baskets: generalizing association rules to correlations*，SIGMOD。<https://doi.org/10.1145/253260.253327>
- all_confidence：Omiecinski (2003), *Alternative interest measures for mining associations in databases*，IEEE TKDE 15(1)。<https://doi.org/10.1109/TKDE.2003.1161582>
- 綜述：Geng & Hamilton (2006), *Interestingness measures for data mining: a survey*，ACM Computing Surveys 38(3)。<https://doi.org/10.1145/1132960.1132963>
- 規則的統計顯著性：Webb (2007), *Discovering significant patterns*，Machine Learning 68(1)。<https://doi.org/10.1007/s10994-007-5006-x>；Benjamini & Hochberg (1995), JRSS-B 57(1)。

### 1.3 用在本專案的做法
1. 同時計算所有度量，但以 **Kulczynski + IR** 作為解讀的主軸，lift 只當輔助（第 3 階段）。
2. 用人工加入 null transaction 的實驗，驗證 null-invariance（第 3 階段 §6）。
3. 用 Kendall τ 和 Top-K 重疊率量化「不同度量的排名差異」，重現 Tan et al. 的結論（第 3 階段 §4）。
4. χ² 檢定搭配多重比較校正，m 的定義參考 Webb (2007)（第 3 階段 §3）。

## 2. Apriori、FP-Growth、Eclat 的效能比較與實作技巧

### 2.1 原始演算法
- Agrawal, Imieliński & Swami (1993), SIGMOD：提出關聯規則問題。<https://doi.org/10.1145/170035.170072>
- **Apriori**：Agrawal & Srikant (1994), *Fast algorithms for mining association rules*，VLDB。逐層產生候選，利用反單調性剪枝，用 hash tree 計數。
- **FP-Growth**：Han, Pei & Yin (2000), *Mining frequent patterns without candidate generation*，SIGMOD。<https://doi.org/10.1145/342009.335372> 用 FP-tree 壓縮資料，遞迴探勘條件式模式基底，不產生候選。
- **Eclat**：Zaki (2000), *Scalable algorithms for association mining*，IEEE TKDE 12(3)。<https://doi.org/10.1109/69.846291> 使用垂直的 tidset 格式和等價類，深度優先搜尋。
- **dEclat（diffset）**：Zaki & Gouda (2003), *Fast vertical mining using diffsets*，KDD。<https://doi.org/10.1145/956750.956788>
- closed 項目集：Pasquier, Bastide, Taouil & Lakhal (1999), ICDT；maximal：Bayardo (1998), *Efficiently mining long patterns from databases*（MaxMiner），SIGMOD。

### 2.2 效能比較的結論
- **FIMI'03/'04 workshop**（Goethals & Zaki, *Advances in frequent itemset mining implementations: report on FIMI'03*，SIGKDD Explorations 6(1), 2004，<http://fimi.uantwerpen.be/>）：在相同的基準資料集上比較數十種實作，結論是**沒有一種演算法在所有資料集和門檻上都最快**。稀疏資料（例如零售資料）在中高門檻時，Apriori 類和 Eclat 類實作都很有競爭力；稠密資料或極低門檻時，FP-Growth 類實作（例如 FP-growth*、LCM）比較好。實作細節（資料結構、記憶體配置）對效能的影響往往比演算法本身還大。
- **Zheng, Kohavi & Mason (2001)**，*Real world performance of association rule algorithms*，KDD。<https://doi.org/10.1145/502512.502572> 他們指出：真實的零售點擊資料和人工的 IBM 資料集分布不同，在人工資料上的演算法排名不一定適用於真實資料。真實資料在低門檻時，頻繁項目集的數量會急遽暴增。
- **Borgelt (2003)**，*Efficient implementations of Apriori and Eclat*，FIMI'03：在 Apriori 中用前綴樹儲存候選並在交易上計數，在 Eclat 中用位元向量或 tid-list，並依支持度排序商品。
- **Bodon (2003)**，*A fast Apriori implementation*，FIMI'03：用 trie 取代 hash tree。

### 2.3 用在本專案的做法
1. Apriori 用 **bitset 交集**計數，取代 hash tree（D9）。理由是這份資料的購物籃大小是重尾分布，hash tree 的成本會被大購物籃主宰。
2. Eclat 第一層的商品依**支持度遞增**排序（Zaki 2000、Borgelt 2003）。diffset 保留為選項，並驗證它在稀疏資料上比較慢（D10）。
3. FP-tree 的項目依全域次數遞減排序，並做單一路徑最佳化（Han et al. 2000）。
4. 效能實驗（第 5 階段）要涵蓋到「項目集數量暴增」的低門檻區間，並記錄輸出大小，因為 Zheng et al. 指出真實資料在這個區間的行為和人工資料不同。

## 3. 使用 UCI Online Retail 資料集的研究
- **Chen, Sain & Guo (2012)**，*Data mining for the online retail industry: A case study of RFM model-based customer segmentation using data mining*，*Journal of Database Marketing & Customer Strategy Management* 19(3), 197–208。<https://doi.org/10.1057/dbm.2012.17>
  - 資料集的原始出處。資料來自英國一家以批發商為主要客戶的線上禮品零售商，期間是 2010-12 到 2011-12。
  - 方法：清理資料後計算 RFM，用 k-means 分群，再用決策樹描述各群。
  - 結論：把顧客分成數個具有商業意義的群體（例如高價值的批發客戶），並提出針對各群的行銷建議。
- UCI 資料集頁面：<https://archive.ics.uci.edu/dataset/352/online+retail>。後續的 Online Retail II（2009–2011）：<https://archive.ics.uci.edu/dataset/502/online+retail+ii>。
- *（待 gemini-vertex 補充：其他使用這份資料做購物籃或關聯規則分析的研究，以及它們採用的 min_sup 和結論。）*

### 用在本專案的做法
1. 清理規則和 Chen et al. 一致（移除取消單、數量或單價非正數的列），並另外移除非商品代碼（D3）。
2. 第 4 階段的 RFM 分析可以和 Chen et al. 的 k-means 結果對照。本專案的 silhouette 分析顯示 k = 2 最好，結構並不明顯，所以改用規則式的五分群。

## 4. 關聯規則用在推薦系統時的評估方式
- **Sarwar, Karypis, Konstan & Riedl (2000)**，*Analysis of recommendation algorithms for e-commerce*，ACM EC。<https://doi.org/10.1145/352871.352887> 比較關聯規則和協同過濾在 top-N 推薦上的表現，使用「保留部分購買、看能不能推薦出來」的評估方式，指標是 recall 和 F1。
- **Lin, Alvarez & Ruiz (2002)**，*Efficient adaptive-support association rule mining for recommender systems*，DMKD 6(1)。<https://doi.org/10.1023/A:1013284820704> 指出固定 min_sup 會讓推薦的涵蓋率不足，提出依使用者或商品調整支持度門檻的方法。
- **Mobasher, Dai, Luo & Nakagawa (2001)**，*Effective personalization based on association rule discovery from web usage data*，WIDM。用「部分 session 當輸入、預測其餘項目」的方式評估規則推薦。
- **Cremonesi, Koren & Turrin (2010)**，*Performance of recommender algorithms on top-N recommendation tasks*，RecSys。<https://doi.org/10.1145/1864708.1864721> 強調 top-N 推薦應該用 precision/recall@N 評估，並說明熱門商品基準的效果常常出乎意料地好，必須納入比較。
- **常見的評估設定**：
  - 留一法（leave-one-out）或保留部分商品，指標用 hit rate@K、precision@K、recall@K，有時加上 MRR 或 NDCG。
  - **時間切分**比隨機切分更接近實際使用情境，也能避免洩漏。
  - 基準方法：熱門商品、商品對商品共現或協同過濾。
  - 同時回報**涵蓋率**（有多少比例的案例能產生推薦）。

### 用在本專案的做法
1. 時間切分（前 9 個月訓練、後 4 個月測試），測試發票內留一，指標用 hit@K、precision@K 和涵蓋率（D20）。
2. 基準方法有兩個：熱門商品（Cremonesi et al.），以及商品對商品共現（較強的基準）。
3. 比較不同的 min_sup，回應 Lin et al. 關於涵蓋率的論點：推薦需要比描述性分析更低的門檻。
4. 比較用 confidence、lift、Kulczynski 排序候選商品的效果，把第 3 階段的 null-invariance 結論延伸到推薦情境。

## 5. gemini-vertex 的補充調查
*（等收到回覆後補上。）*
