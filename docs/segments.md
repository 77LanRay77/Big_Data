# 分群比較、規則穩定性與推薦評估

產生方式：`make segments`（`src/bda/segments_pipeline.py`，相關模組有 `segments.py`、`stability.py`、`recommend.py`、`rfm.py`）。除非特別註明，設定都是 min_sup = 1%、min_conf = 0.5。

## 1. 分群比較（`results/segments_comparison.csv`）

| 比較 | 群 A（發票數） | 群 B（發票數） | 規則數 A / B | 共同規則 | 規則 Jaccard | 商品 Jaccard |
|---|---|---|---|---|---|---|
| 英國 vs 海外（1%） | 17,901 | 1,872 | 1,231 / 4,048 | 201 | **0.040** | 0.32 |
| 英國 vs 海外（2%） | | | 77 / 203 | 25 | 0.098 | 0.18 |
| 平常月份 vs 節慶季（1%） | 13,199 | 6,574 | 1,593 / 2,774 | 473 | **0.121** | 0.37 |
| 平常月份 vs 節慶季（2%） | | | 75 / 142 | 42 | 0.240 | 0.37 |

- **規則集合的重疊非常低**，英國和海外的 Jaccard 只有 4%。即使把門檻提高到 2%，也不到 10%。全體資料的規則（第 3 階段）基本上就是英國的規則，海外市場的購物模式被掩蓋了。
- **注意相同 min_sup 代表的絕對次數不同**：海外 1% = 19 張發票，英國 1% = 179 張。小群體在相同 min_sup 下會產生更多規則（4,048 條），其中一部分是抽樣雜訊。為了區分「真的不同」和「雜訊」，對每條「只在某群出現」的規則，用兩比例 z 檢定比較該項目集在兩群的支持度，並在每個比較方向內做 BH 校正（`unique_rules_with_test`）：
  - 海外獨有的 3,847 條規則中，**90%** 的支持度在校正後仍顯著高於英國；英國獨有的 1,030 條中有 80%。
  - 節慶季獨有的 2,301 條中有 89% 顯著，平常月份獨有的 1,120 條中有 80%。
  - 其餘 10～20% 是「在另一群也有、只是剛好沒過門檻」的規則，不應該解讀為群體差異。

### 1.1 英國 vs 海外：差在哪裡？（`segments_uk_vs_overseas_only_*.csv`、`segments_uk_vs_overseas_item_support.csv`）
- **海外的特徵商品**：兒童午餐和派對用品。ROUND SNACK BOXES SET OF 4 WOODLAND 在海外的支持度是 16.2%，英國只有 2.4%（6.8 倍）；另外還有 PLASTERS IN TIN（OK 繃鐵盒）系列、CHILDRENS CUTLERY、RED RETROSPOT MINI CASES。
- **海外獨有的強規則**：ROUND SNACK BOXES FRUITS → WOODLAND（support 7.5%，conf 0.75；英國只有 0.9%、0.43）、PLASTERS IN TIN 三款互相關聯（support 6.3%）、SPACEBOY LUNCH BOX → ROUND SNACK BOXES WOODLAND。**海外客戶（多為歐洲的批發商和零售店）會成套採購兒童餐具和便當用品。**
- **英國獨有的規則**：JUMBO BAG（大購物袋）系列、GARDENERS KNEELING PAD（園藝跪墊）的不同款式、PAPER CHAIN KIT（聖誕紙鏈）、LUNCH BAG 系列。這些是英國本地禮品店的典型採購。
- 有一批商品在英國的支持度 > 1%，在海外卻幾乎是 0（例如 CHRISTMAS TREE STAR DECORATION、LARGE CIRCULAR MIRROR MOBILE、BEADED CRYSTAL HEART），可能是英國限定的品項，或是不適合國際運送的商品。

### 1.2 平常月份 vs 節慶季（9～11 月）
- **節慶季獨有**：WOODEN STAR/HEART/TREE CHRISTMAS SCANDINAVIAN（北歐風木製聖誕吊飾）三款互相關聯，support 3.9～5.2%，lift 12～13；平常月份的支持度只有 0.2～0.4%。另外還有 HOT WATER BOTTLE（熱水袋）組合、JUMBO BAG VINTAGE DOILY。
- **平常月份獨有**：LUNCH BAG、JUMBO BAG 系列、HEART OF WICKER（藤編愛心）、REGENCY 茶具搭配 CAKESTAND。這些規則在節慶季的 conf 多半只是降到 0.4～0.5，屬於「被季節商品稀釋」，不是消失。
- **商品生命週期是重要的混淆因素**：有些商品只在其中一個期間出現。HOME SWEET HOME 系列家具、HEART MIRROR ANTIQUE WHITE 在平常月份幾乎沒有銷售，是 9 月以後的新品；RED RETROSPOT TRADITIONAL TEAPOT、FINE WICKER HEART 則在節慶季完全沒有銷售，是停產或缺貨。

## 2. 時間穩定性

### 2.1 前 9 個月探勘、後 4 個月驗證（`results/stability_holdout_summary.csv`、`figures/stability_holdout.png`）
訓練期是 2010-12-01 到 2011-08-31（12,383 張發票），驗證期是 2011-09-01 到 2011-12-09（7,390 張）。

| min_sup | 訓練期規則數 | 驗證期 support 維持 | confidence 維持 | 兩者都維持 | 驗證期 lift > 1 |
|---|---|---|---|---|---|
| 2% | 81 | 55.6% | 82.7% | 48.1% | 100% |
| 1% | 1,419 | 35.4% | **90.6%** | **31.2%** | 99.9% |

- **confidence 很穩定，support 不穩定**。confidence 變化的中位數只有 −0.012，但 support 的中位數只剩訓練期的 0.67 倍。
- 造成 support 下降的原因：(a) 驗證期有 294 種新商品，佔驗證期商品出現次數的 8.6%，聖誕商品分走了支持度；(b) 驗證期的購物籃比較大（平均 28.5 對 24.8），但被分散到更多種商品上；(c) 有 658 種訓練期的商品在驗證期完全沒有出現。
- **意涵**：「A 和 B 會一起買」這個關係本身是穩定的（99.9% 的規則在驗證期仍然是正相關），但「這個組合有多常見」會隨季節變動。實務上應該**用 confidence 和 lift 判斷規則是否有效，並且每季重新校準 support 門檻**。
- 驗證期本身探勘到 3,094 條規則，和訓練期的規則 Jaccard 只有 0.11，其中 2,651 條是新出現的，主要是聖誕商品。
- 限制：驗證期剛好就是節慶季，所以「時間」和「季節」的效果混在一起，無法分開。要分開需要兩年以上的資料（例如 Online Retail II）。

### 2.2 逐月探勘（`figures/stability_monthly.png`、`results/stability_monthly_*.csv`）
- **設定**：每月使用 min_sup = 2%、規則長度 ≤ 3，並且**排除大於全期第 99 百分位（218 項）的大購物籃**（理由見 D19）。未排除的版本存在 `stability_monthly_summary_raw.csv`：2011-01 有 25 張超大發票，佔當月約 2%，光是它們就產生了 255,481 條規則（其他月份是 140～835 條），屬於資料假象。
- **每月規則數**在 56（2010-12）到 772（2011-08）之間，7～8 月特別多。這兩個月的 Jaccard 是 0.40，是相鄰月份中最高的。
- **相鄰月份的 Jaccard 只有 0.1～0.4**，隔 6 個月以上幾乎都低於 0.05。規則集合會隨時間快速輪替，季節之間的差異比相鄰月份大得多。
- **持久性**（`stability_rule_persistence.csv`）：在出現過的 1,653 條規則中，**964 條（58%）只出現在一個月**，只有 1 條規則 13 個月中出現了 12 個月。
- **追蹤 12 條最常見的配對規則的逐月 confidence**：JUMBO BAG、LUNCH BAG、REGENCY 茶具的 confidence 大多在 0.5～0.85 之間小幅波動，相當穩定。但有幾次**急遽下跌**，可以對應到**缺貨**：
  - GREEN REGENCY TEACUP → PINK REGENCY TEACUP 在 2010-12 只有 0.05，2011-01 是 0。PINK REGENCY 在 2011-01 完全沒有銷售。
  - ALARM CLOCK BAKELIKE RED → GREEN 在 2011-05 只有 0.02，GREEN 款當月幾乎沒有賣出。
  - 這提供了一個實務用途：**當穩定規則的 confidence 突然下降，通常代表 consequent 商品缺貨**，可以當作庫存監控的訊號。

## 3. 推薦評估（`results/recommend_results.csv`、`figures/recommend_hit_precision.png`）

### 3.1 評估設計
- **時間切分**：規則和熱門度都只用訓練期（前 9 個月）計算，評估只用驗證期（後 4 個月）的購物籃，避免資訊洩漏。
- **留一法**：驗證期每張有 ≥ 2 種商品的發票（6,897 張），用固定 seed 隨機藏起 1 項商品，再用其餘商品產生 K 個推薦。藏起的商品出現在推薦清單中就算命中。
- **指標**：hit rate@K（命中比例），以及 precision@K = hit@K / K（每個案例只有一個正確答案）。hit@10 另外用 1,000 次 bootstrap 估計 95% 信賴區間，並用 McNemar 精確檢定和熱門商品基準做配對比較。
- **模型**：
  - `popularity`：推薦訓練期最熱門、而且不在購物籃裡的商品（基準）。
  - `item_cooccurrence`：Σ P(y|x) 的商品對商品共現分數（強基準）。
  - `rules_{min_sup}_{score}`：對每個候選商品 y，找出所有 X ⊆ 購物籃的規則 X → {y}，取其中最高的 score。score 可以是 confidence、lift 或 Kulczynski。min_sup 有 1%、0.5%、0.3% 三種，min_conf = 0.1，規則長度 ≤ 3。
  - `+pop`：規則數不足 K 個時，用熱門商品補滿。

### 3.2 結果
| 模型 | 涵蓋率 | hit@1 | hit@5 | hit@10（95% CI） | 贏/輸 popularity@10 |
|---|---|---|---|---|---|
| popularity | 100% | 0.4% | 1.7% | 3.2%（2.8–3.6%） | — |
| item_cooccurrence | 98.4% | 3.8% | 8.9% | 13.5%（12.7–14.3%） | 755 / 44 |
| rules 1% confidence | 84.5% | 5.0% | 10.4% | 12.8% | 742 / 81 |
| rules 0.5% confidence | 94.1% | 6.5% | 14.3% | 18.1% | 1,109 / 82 |
| rules 0.5% Kulczynski | 94.1% | 6.6% | 14.2% | 18.5% | 1,183 / 127 |
| rules 0.3% lift | 96.1% | 4.5% | 11.7% | 15.9% | 1,092 / 216 |
| **rules 0.3% Kulczynski + pop** | 100% | **6.7%** | **15.8%** | **20.7%（19.8–21.7%）** | 1,336 / 130 |

所有規則模型和 item_cooccurrence 勝過熱門商品基準的 McNemar 檢定 p 值都 < 10⁻⁹⁷。

- **規則推薦的 hit@10 約是熱門商品基準的 6.5 倍**（20.7% 對 3.2%）。本資料的長尾很明顯（Gini 0.63），熱門商品的命中率很低。
- **降低 min_sup 可以提高涵蓋率和命中率**：1% 時有 15.5% 的案例完全找不到可用的規則；0.3% 時只剩 3.9%。命中率在 0.3% 時達到最高，代表推薦需要的是「長尾」的規則，比描述性分析需要的門檻更低。
- **排序度量的影響**：Kulczynski ≥ confidence > lift。**lift 最差**，因為它偏好冷門的 consequent（第 3 階段的 null-invariance 分析）：冷門商品被推薦得多，但很少命中。用 Kulczynski 排序的 hit@10 比 lift 高 4.8 個百分點。這是第 3 階段理論結論在實際應用上的驗證。
- 熱門商品補位（+pop）只帶來 0.1～0.4 個百分點的小幅提升，因為補位的商品本來就不容易命中。
- 規則推薦（0.3%、Kulc）比 item_cooccurrence 基準高 7 個百分點。規則可以使用多項 antecedent 的條件（例如「已經買了 Regency 綠色和玫瑰杯」），比只看兩兩共現更精準。

## 4. RFM 顧客分群（加分項目，`results/rfm_*.csv`、`figures/rfm_segments.png`）
- **方法**：只用有 CustomerID 的 4,334 位顧客。基準日是最後交易日的隔天（2011-12-10）。R、F、M 各自用排名切成 1～5 分的五分位，再依規則命名成 5 群（`rfm.name_segment`）。另外對 log 轉換並標準化後的 RFM 做 k-means（k = 2..8，依 silhouette 選擇，seed = 42）作為對照。

| 群 | 顧客數 | 最近購買（中位數天數） | 購買次數（中位數） | 消費（中位數，£） | 營收佔比 | 購物籃中位數 |
|---|---|---|---|---|---|---|
| Champions | 969 | 10 | 7 | 2,599 | **67.2%** | 15 |
| Loyal | 843 | 36 | 3 | 930 | 14.7% | 17 |
| Potential | 399 | 18 | 1 | 288 | 1.4% | 13 |
| At risk | 537 | 123 | 3 | 1,033 | 10.7% | 14 |
| Hibernating | 1,586 | 163 | 1 | 286 | 6.0% | 13 |

- **營收高度集中**：22% 的顧客（Champions）貢獻 67% 的營收。
- k-means 的 silhouette 在 k = 2 時最高（0.435），分出的兩群大致對應「活躍高價值」（Champions 和多數 Loyal）與「其他」（Hibernating 全部）。說明 RFM 空間本身沒有很清楚的多群結構，**規則式的五分群比較適合用於商業決策**。對照表在 `rfm_segment_vs_kmeans.csv`。
- **各群的購物籃差異**（min_sup = 2%）：
  - 各群規則集合的 Jaccard（`rfm_rules_jaccard.csv`）：Champions 和 Loyal 是 0.40，Loyal 和 At risk 是 0.33，Potential 和其他群都 ≤ 0.08，**Potential 是購買模式最不同的一群**。
  - **Potential**（新客，只買過一次但最近有購買）的特徵商品是**聖誕季節品**：DARK BIRD HOUSE TREE DECORATION、4 PEAR BOTANICAL DINNER CANDLES、VINTAGE JINGLE BELLS HEART，相對全體的支持度高 4～5.7 倍。他們的主要規則是 PLASTERS IN TIN、PLAYING CARDS、HAND WARMER 這類小額禮品。**這群顧客是被聖誕檔期吸引來的新客。**
  - **Loyal** 的特徵商品是聖誕包裝用品（6 GIFT TAGS、ROLL WRAP VINTAGE CHRISTMAS、SET OF 6 RIBBONS），以及 IVORY WICKER HEART。
  - **At risk**（以前常買，最近 4 個月沒有購買）偏好春夏和戶外商品：PICNIC BASKET WICKER、PAPER VINTAGE CHICK EGG（復活節）、WOODEN UNION JACK BUNTING。這和「最後一次購買在春夏」一致，**他們可能是季節性客戶，而不是真正流失**。
  - **Champions** 的特徵是各種 JUMBO BAG、LUNCH BAG、CHARLOTTE BAG，也就是全系列的袋類補貨。
  - 各群的最強規則都包含 REGENCY 茶具組合，表示這是跨群體的「核心組合」。

## 5. 商業建議
| 建議 | 依據 | 做法 |
|---|---|---|
| **推薦組合（線上「一起買」）** | 推薦評估中 Kulczynski 排序最好 | 用 min_sup ≈ 0.3～0.5% 的規則，以 Kulczynski 排序，不要用 lift；找不到規則時，用共現或熱門商品補位 |
| **系列補齊提示** | 高 IR 規則（rules.md §5.2）：買了同系列 3～4 款的人，有 80～90% 會買最熱門的那款 | 結帳時若購物籃裡有同系列的多款商品，提示「補齊系列」。反方向（向熱門款的買家推冷門款）不要做 |
| **促銷套組** | 網路圖的連通分量（HERB MARKER、REGENCY 茶具、SET OF 3 WOODEN 聖誕裝飾、POPPY'S PLAYHOUSE）和高 Kulczynski 規則 | 把同系列商品組成套組販售（例如 5 種 HERB MARKER 一組），套組價小幅折扣 |
| **海外市場選品** | 海外獨有規則（兒童餐具、OK 繃鐵盒、零食盒） | 針對歐洲客戶推出「兒童午餐套組」，國際網站首頁陳列這些商品 |
| **節慶季陳列** | 9～11 月獨有的北歐木製吊飾規則（lift 12～13） | 8 月底前把 WOODEN STAR/HEART/TREE SCANDINAVIAN 放在相鄰位置或同一頁，並一起補貨 |
| **新客經營** | Potential 群的特徵商品都是聖誕禮品 | 聖誕檔期的新客，隔年第一季用「同系列非季節商品」（例如 PLASTERS IN TIN、PLAYING CARDS）再次接觸 |
| **缺貨監控** | 穩定規則的 confidence 急降對應到缺貨 | 每週監控核心規則（REGENCY、ALARM CLOCK、JUMBO BAG）的 confidence，跌破歷史區間就檢查 consequent 的庫存 |
| **規則維護** | 時間驗證：confidence 有 91% 維持，support 只有 35% 維持 | 每季重新探勘，並依季節調整 min_sup；以 confidence 和 Kulczynski 判斷規則是否失效 |

## 6. 限制
1. 驗證期和節慶季重疊，時間效應和季節效應無法分開。
2. 海外市場只有 1,872 張發票，而且由少數國家主導（德國、法國、愛爾蘭），「海外」並不是同質的群體。
3. 留一法評估的是「同一張發票內的補齊」，不是「下一次購買」。前者比較接近「購物車推薦」的情境。
4. RFM 只涵蓋有 CustomerID 的顧客（佔發票的 93%），而且 2011-12 是不完整的月份，會讓近期顧客的 F、M 被低估。
