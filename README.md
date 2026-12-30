# Online Retail 購物籃分析（對照組實作）

以 UCI Online Retail 資料集（2010-12 到 2011-12，541,909 列）做關聯規則分析：自己實作 Apriori、FP-Growth、Eclat，比較 12 種興趣度量，並做分群、時間穩定性、推薦評估和效能實驗。

- 完整報告：[`REPORT.md`](REPORT.md)
- 期末報告簡報：[`購物籃分析.pptx`](購物籃分析.pptx)（17 頁，含講稿與參考文獻）
- 早期技術版投影片：[`slides.md`](slides.md)（Marp）和 `slides.pdf`，內容與期末簡報不同
- 決策紀錄：[`docs/decisions.md`](docs/decisions.md)
- 各階段說明：`docs/`（literature、eda、data_quality、algorithms、rules、segments、performance、review、review-log）

## 快速開始（使用方式）

需求：Linux、macOS 或 Windows 的 WSL2，以及 Python 3.12、GNU make、git，第一次執行時需要網路來下載資料。

```bash
# 1. 取得程式
git clone https://github.com/77LanRay77/Big_Data.git
cd Big_Data

# 2. 建立虛擬環境並安裝固定版本的套件，下載資料並驗證 sha256，然後清理資料
make data

# 3. 跑完整分析（不含約 2 小時的效能實驗），約 5 分鐘
make all BENCH=quick

# 4. 執行測試
make test

# 5. 開啟互動式 demo，瀏覽器打開 http://localhost:8501
make demo-zh   # 繁體中文版
make demo      # 英文版
```

**只想看結果、不想執行**：直接閱讀 [`REPORT.md`](REPORT.md) 和 [`購物籃分析.pptx`](購物籃分析.pptx)。所有表格都在 `results/`（CSV），所有圖都在 `figures/`（PNG），已經包含在 repo 裡。

**常見問題**
- **需要 Python 3.12 以上**。Makefile 會自動在 PATH 中尋找 `python3.13`、`python3.12`、`python3`，使用第一個版本 ≥ 3.12 的；找不到時會停下來並提示安裝方式。
  - **macOS**：系統內建的 `python3` 通常是 3.9，所以要另外安裝：`brew install python@3.12`，然後重新執行 `make data`。如果之前已經失敗過一次，不需要手動刪除 `.venv`，Makefile 會用 `--clear` 重建它。
  - **Ubuntu/Debian**：`sudo apt install python3.12 python3.12-venv`。
  - 也可以指定路徑：`make data PYTHON=/path/to/python3.12`。
- 沒有 `make`（Windows）：請在 WSL2 中執行；或依照 Makefile 的內容手動執行對應的 `python -m bda.<模組>`（記得先設定 `PYTHONPATH=src`）。
- 完整的效能實驗（`make benchmark`）需要約 2 小時和 16 GB 以上的 RAM；min_sup = 0.2% 時，自寫的 Apriori 峰值約 9 GB。
- 資料檔（`data/`）不放在 repo 裡，第一次執行 `make data` 時會自動從 UCI 下載。

## 一行重現

```bash
make all
```

`make all` 會依序執行：建立 venv 並安裝固定版本的套件 → 下載資料並驗證 sha256 → 清理 → EDA → 資料品質 → 頻繁項目集與 mlxtend 比對 → 關聯規則 → 分群、穩定性與推薦 → 效能實驗 → 投影片 → 全部測試。

**預估執行時間**（20 核 / 50 GB RAM 的 WSL2 環境實測）：

| 步驟 | 時間 |
|---|---|
| `make data`（含下載約 24 MB） | 約 1 分鐘 |
| `make eda quality` | < 1 分鐘 |
| `make mining` | 約 2 分鐘（含 0.2% 門檻的壓縮率計算） |
| `make rules` | 約 1 分鐘 |
| `make segments` | 約 5 分鐘 |
| `make benchmark` | **約 1.5～2 小時**（11 個 min_sup × 5 種演算法 × 5 次，加上擴展性實驗；最多可能有數個 600 秒逾時） |
| `make test` | < 10 秒 |
| **合計** | **約 2 小時**；不跑完整效能實驗（`make all BENCH=quick`）約 10 分鐘 |

記憶體：min_sup = 0.2% 時，自寫的 Apriori 峰值約需 10 GB；建議至少 16 GB RAM。

## 需求
- Python 3.12、GNU make、網路（第一次下載資料）
- 套件版本固定在 `requirements.txt`（pandas 3.1.2、numpy 2.5.5、mlxtend 0.25.0 等）
- 投影片 PDF（選用）：Node.js、Chrome 或 Chromium，以及 CJK 字型。沒有 Chrome 時可以用 headless shell：
  ```bash
  npx @puppeteer/browsers@2.2.0 install chrome-headless-shell@stable
  export CHROME_PATH=<上一步印出的路徑>
  # 如果缺少 libnss3/libnspr4/libasound2，可以用 apt-get download 下載後解壓，再設定 LD_LIBRARY_PATH
  make slides
  ```
  `make slides` 失敗時不會中斷 `make all`（Makefile 裡用 `-` 忽略錯誤），只是不會產生 PDF。

## 常用指令
| 指令 | 用途 |
|---|---|
| `make data` | 下載、驗證、清理，輸出 `results/cleaning_steps.csv` |
| `make eda` / `make quality` | EDA 圖表（`figures/eda_*.png`）和資料品質表（`results/quality_*.csv`） |
| `make mining` | 三種演算法和 mlxtend 逐項比對（`results/mining_equivalence.csv`）、closed/maximal 壓縮率 |
| `make rules` | 規則、12 種度量、多重檢定、排名比較、null-invariance 實驗 |
| `make segments` | 英國／海外、平常／節慶季、時間切分、逐月探勘、推薦評估、RFM |
| `make benchmark` | 完整效能實驗；`make benchmark-quick` 是快速的冒煙測試 |
| `make test` | pytest（含 hypothesis 屬性測試和真實資料的一致性測試） |
| `make typecheck` | mypy 型別檢查 |
| `make demo-zh` / `make demo` | 啟動 Streamlit 互動 demo，繁體中文版／英文版（需要先執行 `make data`） |
| `make clean` | 刪除 results、figures 和處理過的資料 |

## 互動式 demo
```bash
make data      # 第一次需要
make demo-zh   # 繁體中文版，開啟 http://localhost:8501
make demo      # 英文版
```
**語言**：有兩種方式可以切換。(1) 在側邊欄最上方的「語言／Language」選擇；(2) 在網址加上 `?lang=zh` 或 `?lang=en`。中文版會翻譯介面、子群名稱、度量名稱和表格欄名，下載的 CSV 也會使用中文欄名（UTF-8 BOM，可以直接用 Excel 開啟）。**商品名稱維持資料集原本的英文描述，沒有翻譯。**

可以選擇子群（全部、英國、海外、平常月份、節慶季）、min_sup 和 min_conf，用商品描述或代碼查詢規則（可以指定出現在前項或後項），並依 12 種度量排序，也可以下載 CSV。規則是用本專案的 FP-Growth 即時探勘的；為了在小子群上維持互動速度，項目集長度上限是 4，而且 min_sup 至少要對應 15 張發票。

## 專案結構
```
src/bda/
  config.py          路徑、seed、非商品代碼清單
  data.py            下載、sha256 驗證、讀取 Excel
  cleaning.py        逐步清理並記錄每一步
  transactions.py    發票 → 購物籃、one-hot 稀疏矩陣
  eda.py, quality.py EDA 和資料品質
  fim/               自寫演算法：apriori.py、fpgrowth.py、eclat.py、condensed.py（closed/maximal）
  mining.py          第 2 階段流程（和 mlxtend 比對）
  measures.py        12 種興趣度量、χ²、Bonferroni、BH
  rules.py           規則產生
  rules_pipeline.py  第 3 階段流程
  segments.py, stability.py, recommend.py, rfm.py, segments_pipeline.py   第 4 階段
  benchmark.py       第 5 階段（每次執行都在獨立的子行程）
  demo.py            Streamlit demo 背後的函式
app/streamlit_app.py
tests/               pytest
results/             所有表格（CSV）
figures/             所有圖（PNG）
docs/                各階段文件
```

## 重現性
- 所有隨機性都使用 `config.SEED = 42`（抽樣、留一法、bootstrap、k-means、網路圖排版），Makefile 設定 `PYTHONHASHSEED=42`。
- 資料的 sha256 寫在程式中，不一致時會直接報錯。
- 效能實驗的數字會受硬體影響；實驗環境記錄在 `results/benchmark_env.json`。

## 資料來源與授權
- 資料集：Chen, D. (2015). *Online Retail* [Dataset]. UCI Machine Learning Repository. <https://doi.org/10.24432/C5BW33>，採 CC BY 4.0 授權。
- 完整參考文獻見 [`REPORT.md`](REPORT.md) 的「參考文獻」。
