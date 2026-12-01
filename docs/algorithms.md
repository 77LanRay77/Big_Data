# 頻繁項目集演算法：實作、複雜度與取捨

程式碼在 `src/bda/fim/`，執行 `make mining`（`src/bda/mining.py`）。以下符號：n = 交易數（19,773），m = 商品數（3,907），w̄ = 平均購物籃大小（26.2），w_max = 最大購物籃（1,108），|F_k| = 長度 k 的頻繁項目集數，|C_k| = 候選數。

## 0. 共同設計
- **輸入**：每筆交易是排序後的整數 id 清單（`transactions.TransactionData.baskets`），商品代碼和整數 id 的對照在 `items`。
- **輸出**：`dict[tuple[int, ...], int]`，鍵是排序後的項目集，值是**絕對次數**。用整數次數而不是浮點支持度，比對時才能做到逐項「完全一致」。
- **門檻**：`min_count_for(min_sup, n)` 會回傳最小的整數 c，使得 c / n ≥ min_sup。比較方式和 mlxtend 的 `support >= min_support` 完全相同，所以邊界上的項目集不會因為浮點捨入而不一致（測試 `test_min_count_for`，例如 0.1 × 30 = 3.0000000000000004 的情況）。
- **垂直 bitset**：`tidset_bitsets` 把每個商品轉成一個 Python 整數，第 t 個位元代表「是否出現在第 t 筆交易」。n = 19,773 個位元約 2.5 KB；`a & b` 和 `int.bit_count()` 都在 C 層用 64 位元的字一次處理，每次交集約 310 個字的運算。

## 1. Apriori（`fim/apriori.py`）
**演算法**：逐層進行。L₁ → 用 F_{k-1} × F_{k-1} 合併共同 (k-2) 前綴的項目集產生 C_k → 依反單調性剪枝（任何 (k-1) 子集不頻繁，候選就刪除）→ 計數 → F_k。

**支持度計數：選 bitset 交集，不用 hash tree。理由：**
1. hash tree（Agrawal & Srikant 1994）要對**每筆交易**列舉它的 k-子集，再去樹裡比對。本資料的購物籃重尾很明顯：一張 1,108 項的發票有 C(1108,2) ≈ 61 萬個二項子集、C(1108,3) ≈ 2.3 億個三項子集。即使只有少數大購物籃，hash tree 的成本也會被它們主宰。
2. bitset 的成本只和**候選數**有關：每個候選做一次 AND 加上 popcount，代價是 O(n/64)，與購物籃大小無關。
3. 再加上「前綴快取」：保存 F_{k-1} 每個項目集的 bitset，C_k 的 bitset = bits(前綴) & bits(最後一項)，所以每個候選**只需要一次 AND**，不必做 k-1 次。
4. 代價是記憶體：要保存 |F_{k-1}| 個 2.5 KB 的 bitset。min_sup = 0.5% 時 |F_2| = 8,085，約 20 MB，可以接受。

**複雜度**：候選產生在每個前綴群組內是 O(|F_{k-1}|²) 的最壞情況，剪枝檢查每個候選 O(k)；計數是 O(|C_k| · n/64)。總計約 Σ_k |C_k| · (k + n/64)。

**取捨**：這個實作其實是「水平產生候選、垂直計數」的混合，和 Zaki 的 Eclat 很接近。差別在於 Apriori 仍然**逐層**進行，並且做完整的子集剪枝；Eclat 則是深度優先，只檢查兩個生成者。第 5 階段的效能差異主要來自這裡。

## 2. FP-Growth（`fim/fpgrowth.py`）
**演算法**（Han, Pei & Yin 2000）：
1. 第一次掃描：計算商品次數，刪除不頻繁的商品。
2. 第二次掃描：每筆交易依「全域次數遞減、次數相同時依 id」排序，插入 FP-tree。共用前綴的路徑會合併，並用 header table 加上 node-link 串起同一個商品的所有節點。
3. 從 header table 的**最不頻繁**商品開始：沿 node-link 收集條件式模式基底（路徑加上次數），建立條件式 FP-tree，再遞迴探勘。
4. **單一路徑最佳化**：條件樹如果只剩一條路徑，就直接列舉路徑上的所有組合，支持度取組合中次數最小的節點，不必再遞迴。

**複雜度**：建樹是 O(Σ|t|·log m)（排序）。樹的節點數 ≤ Σ|t|，但前綴共用通常讓它小很多。探勘成本和條件樹的總大小成正比，最壞情況是指數級（輸出本身就可能是指數級）。

**取捨**：
- 優點：不產生候選，只掃描兩次資料。在稠密資料（共用前綴多）上壓縮效果好。
- 缺點：純 Python 實作時，每個節點都是一個物件，指標追蹤和建立條件樹的直譯器成本很高。本資料**稀疏**（3,907 種商品、平均 26 種），前綴共用率低，樹的壓縮效果有限。所以在中高 min_sup 下，FP-Growth 比 bitset 版的 Apriori 和 Eclat 慢（見 `results/mining_equivalence.csv` 的 seconds 欄位和第 5 階段）。
- 測試用 Han 教科書表 6.1 的例子驗證樹的節點數（10 個）和條件式模式基底（`test_fptree_shares_prefixes`）。

## 3. Eclat（加分項目，`fim/eclat.py`）
**演算法**（Zaki 2000）：使用垂直格式，以前綴等價類做深度優先搜尋。同一個前綴 P 底下的兩個延伸 PX、PY 取 tidset 交集，就得到 PXY。
- **tidset 模式**：保存 t(PX)，support = |t(PX)|。
- **diffset 模式（dEclat，Zaki & Gouda 2003）**：保存 d(PX) = t(P) \ t(PX)；d(PXY) = d(PY) \ d(PX)，support(PXY) = support(PX) − |d(PXY)|。在稠密資料上，diffset 比 tidset 小很多。
- **項目排序**：第一層依支持度**遞增**排序。小的 tidset 放在前面，交集結果會比較快變小，可以提早剪枝（Zaki 2000 的建議）。

**複雜度**：每個被檢查的項目集只需要一次 O(n/64) 的交集。深度優先時，記憶體只需要保存目前路徑上各層的等價類，不像 Apriori 要保存整層。

**取捨**：本資料稀疏，tidset 本來就小，diffset 反而比較大（|d| = |t(P)| − |t(PX)|，通常接近 |t(P)|）。所以實測 diffset 比 tidset 慢（約 1.5～2 倍），這和 Zaki & Gouda 的結論一致：diffset 適合稠密資料。主流程使用 tidset 模式。

## 4. closed 與 maximal 項目集（`fim/condensed.py`）
- **定義**：X 是 closed，代表沒有任何超集的支持度和 X 相同；X 是 maximal，代表沒有任何超集是頻繁的。maximal ⊆ closed ⊆ frequent。
- **只需要檢查「直接超集」**：如果某個超集 Y ⊋ X 的支持度等於 X，那麼 X 和 Y 之間的任何 X∪{y} 支持度都夾在中間，所以也會相等。maximal 的情況同理，因為反單調性保證頻繁超集的子集也是頻繁的。
- **實作**：對每個長度 ≥ 2 的頻繁項目集，列舉它的 (k-1) 子集，標記「不是 maximal」；如果子集的支持度相同，再標記「不是 closed」。時間 O(Σ|X|)，比兩兩比較的 O(|F|²) 快很多。
- **驗證**：屬性測試確認 (a) maximal ⊆ closed ⊆ frequent，(b) closed 集合是**無損**的：每個頻繁項目集的支持度都等於包含它的 closed 集合中最大的支持度。真實資料另外用「閉包 = 所有包含 X 的交易的交集」抽樣 3,000 個項目集交叉驗證。

### 結果（`results/mining_compression.csv`、`figures/mining_itemsets.png`）
| min_sup | 頻繁 | closed | maximal | maximal 壓縮倍數 | 最長項目集 |
|---|---|---|---|---|---|
| 5% | 36 | 36 | 36 | 1.00 | 1 |
| 2% | 389 | 389 | 321 | 1.21 | 3 |
| 1% | 2,007 | 2,007 | 1,445 | 1.39 | 5 |
| 0.5% | 17,080 | 17,080 | 11,099 | 1.54 | 6 |
| 0.3% | 174,563 | 169,041 | 90,226 | 1.93 | 10 |
| 0.2% | 7,873,148 | 3,597,702 | 1,355,380 | 5.81 | 16 |

**觀察**：
- min_sup ≥ 0.5% 時，**每個頻繁項目集都是 closed**（closed 壓縮率 = 1）。在稀疏的零售資料中，兩個項目集要剛好出現在同一批交易裡的機率很低。這不是程式錯誤，已經用獨立的閉包計算抽樣驗證過。
- min_sup 降到 0.3% 以下時，項目集數量**爆炸性成長**：0.3% → 0.2% 增加 45 倍，同時 closed 和 maximal 的壓縮效果才開始明顯（0.2% 時 closed 壓縮 2.2 倍、maximal 壓縮 5.8 倍）。原因是極低的門檻下，少數大批發購物籃裡的大量組合開始變得「頻繁」，這些組合的支持度多半相同（來自同一群交易），所以會出現很多非 closed 的項目集。第 5 階段會量化這一點。
- 0.3% 和 0.2% 只用 Eclat 計算壓縮率；和 mlxtend 的逐項比對只做提案指定的四個門檻（見 decisions.md D11）。

## 5. 正確性驗證總表
| 驗證 | 方法 | 結果 |
|---|---|---|
| 和 mlxtend 完全一致 | 5%、2%、1%、0.5% 四個門檻下，3 種自寫演算法（另加 Eclat-diffset）× mlxtend apriori/fpgrowth，逐一比對項目集與整數次數 | 全部一致：0 個多出、0 個缺少、0 個次數不符（`results/mining_equivalence.csv`） |
| mlxtend 浮點支持度 | 檢查 support × n 是不是整數 | 最大誤差 0 |
| 隨機小資料 | hypothesis：150 組隨機資料庫 × 6 種 min_sup，和暴力枚舉比對；另有 max_len、反單調性、condensed 無損、和 mlxtend 比對等屬性測試 | 通過 |
| 教科書例子 | Han 表 6.1：13 個頻繁項目集，FP-tree 共 10 個節點 | 通過 |

## 6. 參考文獻
- Agrawal, R., & Srikant, R. (1994). Fast algorithms for mining association rules. *VLDB*.
- Han, J., Pei, J., & Yin, Y. (2000). Mining frequent patterns without candidate generation. *SIGMOD*.
- Zaki, M. J. (2000). Scalable algorithms for association mining. *IEEE TKDE*, 12(3).
- Zaki, M. J., & Gouda, K. (2003). Fast vertical mining using diffsets. *KDD*.
- Pasquier, N., et al. (1999). Discovering frequent closed itemsets for association rules. *ICDT*.
- Han, J., Kamber, M., & Pei, J. (2011). *Data Mining: Concepts and Techniques* (3rd ed.), Ch. 6.
