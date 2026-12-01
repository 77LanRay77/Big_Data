# 關聯規則與興趣度量

產生方式：`make rules`（`src/bda/rules_pipeline.py`）。規則產生器是自己寫的（`src/bda/rules.py`），利用 consequent 的信賴度反單調性逐層擴充 consequent，並用屬性測試確認和 mlxtend `association_rules` 的規則集合、support、confidence、lift、leverage、Kulczynski、Jaccard 完全一致（`tests/test_rules_measures.py`）。

**主設定**：min_sup = 1%、min_conf = 0.5，共 **956 條規則**（長度 2/3/4/5 各有 251/550/137/18 條）。選擇理由見 decisions.md D13。

## 1. 信賴度門檻的敏感度分析（`results/rules_sensitivity.csv`、`figures/rules_conf_sensitivity.png`）

| min_sup | conf ≥ 0.3 | conf ≥ 0.5 | conf ≥ 0.7 |
|---|---|---|---|
| 5% | 0 | 0 | 0 |
| 2% | 167 | 61 | 13 |
| 1% | 1,937 | **956** | 287 |
| 0.5% | 41,890 | 23,149 | 9,362 |

- min_sup = 5% 時，所有頻繁項目集都只有一個商品，**一條規則都沒有**。提案如果只用 5%，會得到空的結果。
- 在 min_sup = 1% 下，conf 從 0.3 提高到 0.7，規則數量變成約 1/7，lift 的中位數從 10.6 升到 15.6，涵蓋的不同商品從 245 種降到 94 種。高門檻留下的是同系列商品的組合（例如不同顏色的同款商品），低門檻才會出現跨系列的組合。
- conf ≥ 0.7 時，IR > 0.5 的比例反而上升（28.5% → 63.8%）。原因是高信賴度的規則常常是「冷門商品 → 熱門商品」：冷門商品被買時通常會搭配熱門商品，但反過來不成立。

## 2. 度量的計算（`src/bda/measures.py`）
| 度量 | 公式（A → B） | null-invariant |
|---|---|---|
| support | P(AB) | — |
| confidence | P(B\|A) | — |
| lift | P(AB) / (P(A)P(B)) | 否 |
| leverage | P(AB) − P(A)P(B) | 否 |
| conviction | (1 − P(B)) / (1 − conf) | 否 |
| χ²（df = 1，不做連續性校正） | N(ad − bc)² / (n_A n_B n_¬A n_¬B) | 否 |
| all_confidence | P(AB) / max(P(A), P(B)) | 是 |
| max_confidence | max(P(B\|A), P(A\|B)) | 是 |
| Kulczynski | ½(P(B\|A) + P(A\|B)) | 是 |
| cosine | P(AB) / √(P(A)P(B)) | 是 |
| Imbalance Ratio | \|n_A − n_B\| / (n_A + n_B − n_AB) | 是 |
| Jaccard（額外） | n_AB / (n_A + n_B − n_AB) | 是 |

單元測試用 Han 教科書表 6.9 的 milk/coffee 資料集 D1、D3、D4 驗證：all_conf、max_conf、Kulc、cosine 都是 0.91，lift 是 9.26，χ² 是 90,557。χ² 和 `scipy.stats.chi2_contingency(correction=False)` 的結果一致。

## 3. 多重檢定校正（`results/rules_significance.csv`、`results/rules_significance_grid.csv`）
- **假設數 m**：m 取「從頻繁項目集可以形成的所有規則（不設信賴度門檻）」，在 1% 時 m = 3,716。只用通過信賴度門檻的 956 條當 m 會低估檢定次數，因為信賴度門檻本身就是看過資料之後才做的篩選（Webb 2007）。
- **結果**：主設定的 956 條規則在未校正、Bonferroni、BH 三種情況下**全部顯著**（α = 0.05），而且全部都是正相關（lift > 1）。其中最大的 p 值只有 7 × 10⁻¹⁸³。
- **為什麼全部顯著**：在稀疏資料裡，P(A) 和 P(B) 都很小（≤ 11%），一個組合只要支持度 ≥ 1%，就已經遠高於獨立時的期望值 P(A)P(B)（通常 < 0.1%）。再加上 N ≈ 2 萬，χ² 的檢定力極高。
- **校正真正有作用的地方**：在 min_sup = 0.5%、不設信賴度門檻時（88,734 條規則），未校正有 88,726 條顯著，Bonferroni 剩 88,638 條（少了 88 條），BH 是 88,726 條；同時出現 8 條 lift < 1.2、p 值最高到 0.32 的規則。也就是說，**統計顯著性只能排除最邊緣的規則，不能用來排序「有趣程度」**。顯著性應該當作最低門檻，排序要靠效果量（lift、Kulczynski 等）。
- **限制**：同一個項目集產生的規則彼此相關，交易之間也不完全獨立（同一位顧客的多張發票）。BH 在正相關的情況下仍然有效（Benjamini & Yekutieli 2001 的 PRDS 條件），Bonferroni 則是保守的上界。

## 4. 排名比較（`figures/rules_ranking_heatmap.png`、`results/rules_kendall_tau.csv`、`results/rules_top20_overlap.csv`、`results/rules_top20_by_measure.csv`）
- **Kendall τ-b（956 條規則的完整排名）** 可以分成三群：
  1. **「關聯強度」群**：cosine、χ²、Jaccard、all_confidence、Kulczynski、lift 之間 τ = 0.56～0.97，其中 cosine 和 χ² 的 τ 高達 0.97。這是因為 2×2 表的 χ²/N 等於 φ²，而在 P(A)、P(B) 都很小時，φ ≈ cosine。
  2. **「方向性」群**：confidence、conviction、max_confidence 之間 τ = 0.87～0.94。
  3. **「頻率」群**：support 和 leverage 之間 τ = 0.84。在稀疏資料中 P(A)P(B) 很小，所以 leverage ≈ support。
  - **IR 和其他度量大多負相關**，例如和 all_confidence 的 τ = −0.78。IR 衡量的是不平衡，不是關聯強度，所以它應該和 Kulczynski 搭配使用，不能單獨排序。
- **Top-20 重疊率**：lift、Kulczynski、cosine、Jaccard、χ² 的 Top-20 有 90～100% 重疊，幾乎全是「HERB MARKER」（香草標籤，共 5 種）的組合。support 和 leverage 的 Top-20 有 85% 重疊，但和 lift 系列的 Top-20 **完全沒有重疊**。IR 的 Top-20 和所有其他度量都沒有重疊。
- **意涵**：選哪一種度量排序，會得到完全不同的「最佳規則」。support/leverage 偏好熱門商品（JUMBO BAG 系列），lift/cosine 偏好「冷門但幾乎總是一起買」的系列商品（HERB MARKER、REGENCY 茶具）。推薦系統的目標不同，就應該選不同的度量（見第 4 階段的推薦評估）。

## 5. 案例分析

### 5.1「強但無趣」的規則（`results/rules_case_strong_uninteresting.csv`）
**先說明一個數學事實**：conf ≥ 0.5 時，lift = conf / P(B) ≥ 0.5 / P(B)。本資料中最熱門的商品 P(B) = 11.1%，所以**任何規則的 lift 都 ≥ 4.5**；實際最小值是 4.74。因此在這份資料裡，教科書上「support 和 confidence 都高，但 lift ≈ 1」的典型情況（例如 Han 書中的 game → video）**根本不存在**。所以我改用第二種定義：support 在前 25%、conf ≥ 0.6，而且 **Kulczynski ≈ 0.5**，代表雙向的條件機率一高一低，整體來說是「中性」的。每個 consequent 只取一條，共 5 條：

| # | 規則 | sup | conf | lift | Kulc | IR | 解讀 |
|---|---|---|---|---|---|---|---|
| 1 | JUMBO STORAGE BAG SUKI + JUMBO BAG PINK POLKADOT → JUMBO BAG RED RETROSPOT | 2.1% | 0.80 | 7.6 | 0.50 | 0.72 | 紅點大袋是最熱門的商品之一（10.6%）。買粉紅袋的人多半也會買紅點袋，但買紅點袋的人只有約 20% 會買這組；「推薦紅點袋」幾乎沒有增量價值，因為顧客本來就會買 |
| 2 | RED RETROSPOT CHARLOTTE BAG + CHARLOTTE BAG PINK POLKADOT → CHARLOTTE BAG SUKI DESIGN | 1.7% | 0.63 | 14.1 | 0.50 | 0.33 | 同系列不同花色，lift 很高但 Kulc 只有 0.5：反方向（Suki → 另外兩款）只有 37% |
| 3 | SET/6 RED SPOTTY PAPER CUPS → SET/20 RED RETROSPOT PAPER NAPKINS | 1.5% | 0.69 | 13.9 | 0.50 | 0.50 | 派對用品搭配。紙巾比紙杯熱門很多，所以反方向很弱 |
| 4 | ALARM CLOCK BAKELIKE IVORY → ALARM CLOCK BAKELIKE RED | 1.9% | 0.65 | 12.3 | 0.50 | 0.39 | 同款鬧鐘的不同顏色。代表「顏色選擇」而不是「互補商品」，對交叉銷售的意義有限 |
| 5 | RED RETROSPOT CHARLOTTE BAG + CHARLOTTE BAG PINK POLKADOT → WOODLAND CHARLOTTE BAG | 1.6% | 0.62 | 14.8 | 0.51 | 0.30 | 和 #2 是同一個系列，說明 Charlotte Bag 是一整組被批發商一起採購 |

**結論**：這些規則的 lift 都很高（7～15 倍），單看 lift 會以為是強關聯，但 Kulczynski 揭露它們只有單一方向成立。至於「無趣」：#1 的 consequent 本身就很熱門，推薦它的增量很小；#2、#4、#5 是同款商品的顏色變體，屬於可以預期的組合，沒有新的商業洞察。

### 5.2 不平衡規則（IR 很高，`results/rules_case_imbalanced.csv`）
| # | 規則 | P(A) | P(B) | conf | Kulc | IR |
|---|---|---|---|---|---|---|
| 1 | JUMBO BAG SCANDINAVIAN BLUE PAISLEY + JUMBO STORAGE BAG SUKI + JUMBO BAG PINK POLKADOT → JUMBO BAG RED RETROSPOT | 1.1% | 10.6% | 0.88 | 0.49 | 0.88 |
| 2 | LUNCH BAG CARS BLUE + LUNCH BAG SUKI DESIGN + LUNCH BAG PINK POLKADOT → LUNCH BAG RED RETROSPOT | 1.4% | 7.9% | 0.79 | 0.46 | 0.80 |
| 3 | GREEN REGENCY TEACUP AND SAUCER + REGENCY TEA PLATE ROSES → ROSES REGENCY TEACUP AND SAUCER | 1.1% | 5.4% | 0.91 | 0.55 | 0.77 |
| 4 | WOODLAND + STRAWBERRY + SUKI + PINK POLKADOT CHARLOTTE BAG → RED RETROSPOT CHARLOTTE BAG | 1.1% | 5.2% | 0.92 | 0.56 | 0.77 |
| 5 | ROSES REGENCY TEACUP AND SAUCER + REGENCY TEA PLATE GREEN → GREEN REGENCY TEACUP AND SAUCER | 1.2% | 5.1% | 0.88 | 0.54 | 0.75 |

**共同模式**：antecedent 是 3～4 個商品的「長組合」（支持度約 1%），consequent 是同系列中最熱門的單品（5～11%）。confidence 高達 0.8～0.9，但 IR 也達到 0.75～0.88，Kulczynski 約 0.5。依照 Wu, Chen & Han (2010) 的建議，**Kulc ≈ 0.5 加上高 IR 應該解讀為「不平衡」，而不是「強關聯」**。商業上的意義是：已經買了同系列 3～4 款的批發商，很可能會「補齊」最熱門的那一款。這適合做「補齊系列」的提示，但不適合反過來，向買了紅點袋的人推薦 Scandinavian 藍色袋。

## 6. null-transaction 實驗（`figures/rules_null_invariance.png`、`results/rules_null_experiment.csv`）
- **設計**：選 4 條規則（lift 最高、support 最高、Kulc 最接近 0.5、IR 最高）。加入 k·N 筆空交易，k ∈ {0, 0.5, 1, 2, 5, 10, 20, 50, 100}。空交易只會改變 N，n_AB、n_A、n_B 都不變，所以直接用計數公式重算即可。另外有屬性測試（`test_null_invariance_property`）確認 200 組隨機 2×2 表在任何 k 下都成立。
- **結果**：
  - lift 和 N 成正比：k = 100 時變成 **101 倍**（HERB MARKER 規則從 78.8 升到 7,956）。
  - χ² 約變成 100～120 倍（15,950 → 1,615,059）。
  - leverage 趨近 0：P(AB) 和 P(A)P(B) 都被稀釋。
  - conviction 只增加 1～12%：當 P(B) → 0 時，conviction → 1/(1 − conf)。
  - all_confidence、max_confidence、Kulczynski、cosine、IR、Jaccard **完全不變**（相對值恆為 1.000）。
- **結論**：實驗驗證了 Tan et al. (2002) 和 Wu et al. (2010) 的理論。在「沒有買 A 也沒有買 B 的交易」很多的零售資料中（本資料任何一對商品，A、B 都沒有出現的交易都佔 78% 以上；因為最熱門的兩項商品支持度只有 11.1% 和 10.6%），lift 和 χ² 的大小大部分反映的是「商品有多冷門」，而不是「關聯有多強」。這也是第 4 節中 lift 的 Top-20 被冷門的 HERB MARKER 佔滿的原因。

## 7. 視覺化
- `figures/rules_support_confidence.png`：support（對數）對 confidence 的散佈圖，顏色是 log2(lift)，點的大小代表規則長度。可以看到高 lift 的規則集中在低 support 的區域，support 高的規則 lift 反而偏低，這是 lift 偏好冷門商品的直接證據。
- `figures/rules_network.png`：依 lift 取前 80 條兩項規則畫成網路圖。連通分量（`results/rules_network_components.csv`）幾乎都對應到「商品系列」：HERB MARKER（5 種香草）、SET OF 3 WOODEN 聖誕裝飾（4 種）、REGENCY 茶具、POPPY'S PLAYHOUSE、KEY FOB 等。
- `figures/rules_measure_correlation.png`：度量之間的 Spearman 相關矩陣，結論和 Kendall τ 相同。cosine 和 χ² 的 ρ = 1.00，all_conf 和 Jaccard 的 ρ = 0.99。

## 8. 敏感度：商品代碼大小寫正規化（D4，`results/rules_case_sensitivity.csv`）
把 StockCode 全部轉成大寫（商品從 3,907 種變成 3,798 種）後重新探勘：規則從 956 條變成 962 條，共同的規則有 955 條，Jaccard = **0.992**。只有 1 條規則消失、7 條新增，新增的是原本被大小寫拆開而支持度不足的組合。**結論：大小寫問題對主要結果的影響可以忽略**，主分析維持原樣是合理的。

## 9. 本階段的主要發現
1. 5% 的門檻沒有任何規則，1% 是能產生有意義規則數量的最高門檻。
2. conf ≥ 0.5 時，lift ≥ 4.5 是數學上的必然，所以「lift ≈ 1 的強規則」在這份資料裡不存在。真正需要提防的是**不平衡**（高 IR、Kulc ≈ 0.5），而不是不相關。
3. 統計檢定幾乎無法篩掉任何規則，排序要依靠效果量；不同度量的 Top-20 可能完全不重疊。
4. null-invariant 度量在實驗中完全不受空交易影響，lift 和 χ² 則是和 N 成正比。所以在這份稀疏資料中，報告規則時應該以 Kulczynski 搭配 IR 為主，lift 只當輔助。

## 參考文獻
- Tan, P.-N., Kumar, V., & Srivastava, J. (2002). Selecting the right interestingness measure for association patterns. *KDD*.
- Wu, T., Chen, Y., & Han, J. (2010). Re-examination of interestingness measures in pattern mining: a unified framework. *DMKD*, 21(3).
- Han, J., Kamber, M., & Pei, J. (2011). *Data Mining: Concepts and Techniques* (3rd ed.), §6.3.
- Webb, G. I. (2007). Discovering significant patterns. *Machine Learning*, 68(1).
- Benjamini, Y., & Hochberg, Y. (1995). Controlling the false discovery rate. *JRSS-B*, 57(1).
- Benjamini, Y., & Yekutieli, D. (2001). The control of the false discovery rate in multiple testing under dependency. *Annals of Statistics*, 29(4).
