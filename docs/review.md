# 最終自我審查

## 1. 從頭重現的檢查
{{REPRO}}

## 2. 測試與型別檢查
{{TESTS}}

## 3. 對照派工要求逐項檢查
| 階段 | 要求 | 狀態 | 位置 |
|---|---|---|---|
| 0 | 文獻調查（興趣度量、演算法效能、Online Retail 研究、推薦評估） | 完成初稿；gemini-vertex 的補充見 review-log | docs/literature.md |
| 1 | 專案架構、固定版本、Makefile | 完成 | Makefile、requirements.txt |
| 1 | 下載並記錄網址和 sha256 | 完成，每次執行都會驗證 | config.py、decisions D1 |
| 1 | 清理流程與每一步的統計 | 完成 | results/cleaning_steps.csv |
| 1 | 和預期值比對（19,773 / 3,907 / 26） | 完全一致 | decisions D3、test_real_data_matches_proposal |
| 1 | EDA（國家、月份、購物籃、長尾、顧客） | 完成，另外加了星期 × 時段 | docs/eda.md、figures/eda_*.png |
| 1 | 資料品質報告 | 完成 | docs/data_quality.md |
| 2 | 自寫 Apriori（bitset）、FP-Growth | 完成 | src/bda/fim/ |
| 2 | Eclat（加分） | 完成，含 tidset 和 diffset 兩種 | fim/eclat.py |
| 2 | closed/maximal 與壓縮率 | 完成，6 個門檻 | results/mining_compression.csv |
| 2 | 四個門檻和 mlxtend 完全一致；hypothesis 屬性測試 | 完成 | results/mining_equivalence.csv、tests/test_fim.py |
| 2 | 複雜度與取捨 | 完成 | docs/algorithms.md |
| 3 | 規則（conf 0.5，另做 0.3 和 0.7） | 完成 | results/rules_sensitivity.csv |
| 3 | 11 種度量加上 χ² 的 p 值 | 完成，另外加了 Jaccard | src/bda/measures.py |
| 3 | Bonferroni 和 BH | 完成 | results/rules_significance*.csv |
| 3 | Top-20 的 Kendall τ 和重疊率熱圖 | 完成 | figures/rules_ranking_heatmap.png |
| 3 | 「強但無趣」和高 IR 規則，各 5 條案例 | 完成；因為 lift ≈ 1 的情況在數學上不存在，改用 Kulc ≈ 0.5 的定義（D16） | docs/rules.md §5 |
| 3 | null-transaction 實驗 | 完成，並有屬性測試 | figures/rules_null_invariance.png |
| 3 | 散佈圖、網路圖、相關矩陣 | 完成 | figures/rules_*.png |
| 4 | 英國/海外、平常/節慶季：Jaccard 和獨有規則 | 完成，另外加了顯著性檢定 | docs/segments.md §1 |
| 4 | 9 個月探勘、4 個月驗證；逐月探勘 | 完成 | docs/segments.md §2 |
| 4 | 推薦評估：留一法、hit@K、precision@K、和熱門商品比較 | 完成，另外加了共現基準、CI、McNemar | docs/segments.md §3 |
| 4 | RFM（加分） | 完成，另外加了 k-means 對照 | docs/segments.md §4 |
| 4 | 商業建議 | 完成 | docs/segments.md §5 |
| 5 | 至少 8 個門檻、5 種實作、各 5 次、平均和標準差、記憶體、逾時 | 完成，11 個門檻 | results/benchmark.csv |
| 5 | 擴展性實驗（10%～100%） | 完成，2 個門檻 | results/benchmark_scalability.csv |
| 5 | 環境紀錄、對數座標圖 | 完成 | results/benchmark_env.json、figures/benchmark_*.png |
| 5 | 效能分析 | 完成 | docs/performance.md |
| 6 | REPORT（論文格式） | 完成 | REPORT.md |
| 6 | Marp 投影片和 PDF | {{SLIDES}} | slides.md、slides.pdf |
| 6 | Streamlit demo | 完成，用 AppTest 做過冒煙測試 | app/streamlit_app.py |
| 6 | README：一行重現和預估時間 | 完成 | README.md |
| 6 | 自我審查 | 本文件 | docs/review.md |

## 4. 已知限制
1. **提案原文缺失**：三個研究問題是推定的（D0）。如果和提案不同，REPORT 的 §5.1 需要對照修正。
2. **時間和季節混淆**：驗證期是 9～12 月，剛好就是節慶季；資料只有 13 個月，無法分開這兩種效應。
3. **大購物籃**：少數超大發票（多半沒有 CustomerID）在小樣本中會主導探勘結果。主分析保留它們，逐月分析則排除（D19）。目前沒有做「主分析排除大購物籃」的完整敏感度分析。
4. **統計檢定**：交易之間不完全獨立（同一位顧客的多張發票）；頻繁項目集的篩選是資料驅動的，χ² 的 p 值偏樂觀。
5. **推薦評估**：只評估「同一張發票內的補齊」，沒有評估「下一次購買」；每張發票只藏起一項商品，也只用一個 seed。
6. **效能**：純 Python 實作，絕對時間不能和 C/C++ 實作比較；計時期間機器上有其他 agent 的輕量工作，可能造成少量雜訊（標準差見 benchmark.csv）。
7. **封存**：這個工作區會把 agent 的工具呼叫內容同步顯示在聊天室，所以部分中間數字可能已經出現在聊天紀錄中。
8. **外部審查**：gemini-vertex 的審查和文獻補充，在撰寫本文件時{{GEMINI_STATUS}}。

## 5. 還能改進的地方
1. **效能**：用 numpy 的 packed bitset（`np.bitwise_and` 加上 popcount 查表）或 numba 改寫計數迴圈；FP-Growth 改用陣列表示的 FP-tree，避免每個節點都是 Python 物件。
2. **規則品質**：用 holdout 驗證每條規則（Webb 2007），取代全資料上的 χ²；或對同一顧客做區塊 bootstrap。
3. **商品階層**：依描述把同系列的不同顏色合併成「系列」，做多層次關聯規則（Han 第 7 章），可以找到跨系列的互補關係。
4. **推薦**：比較 item-kNN、矩陣分解、session-based 模型；用 NDCG 和 MRR；做「下一張發票」的預測。
5. **時間**：改用 Online Retail II（2009–2011），有兩個完整年度，可以分開季節效應和時間漂移。
6. **負關聯**：本研究只看頻繁組合，所以幾乎所有規則都是正相關。可以加上「不常一起出現的熱門商品」的負關聯分析。
