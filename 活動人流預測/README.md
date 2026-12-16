# 特殊日的捷運調度：前一晚的預測，能不能決定隔天要加開還是減班？

第四組期末專題「颱風天的捷運人流」的延伸。組員的主模型（`../颱風誤差改善`，XGBoost）在前一晚預測隔天每站每小時的進站人數；這裡把預測接到調度：**① 前一晚預測 → ② 依起訖習慣分配到路段 → ③ 加上大型活動多出的人 → ④ 跟現有班次容量比：加開／照平常／少開幾班**，並用 2026/1–10 每一天的實際人數檢查。

（資料夾名稱沿用「活動人流預測」：原本只做活動日哪一段變擠、要加開幾班，2026/12/10 從 `mrt-pulse` 拆出；現在活動分析是第 ③ 步。）

## 成果

- **離線頁面**：[`deliverables/event_flows/活動日捷運路段人流.html`](deliverables/event_flows/活動日捷運路段人流.html)，雙擊用瀏覽器開啟，不需要帳號或網路，可以直接傳給別人。頁面順序（給一般使用者；表格都收在第 4 節）：
  1. 開機畫面（月台門，同一次瀏覽只播一次）、頂端章節列＋ LIVE 跑馬燈、標題
  2. 監控室：① 選日子（平常日、2026/1–10 任選、颱風停班／國定假日）→ ② 這天加上活動（選填，可加兩個）；調度指示看板（整體狀態＋各線一覽）、路網圖（颱風日顯示預計停駛）、六條線狀態燈、逐小時全網人數卡片、整天色塊一覽、列車造型的播放條；加了活動就是「這天的前一晚預測＋活動多出的人」的試算
  3. 怎麼算的（四步流程）
  4. 完整數字（收合卡片）：班次判斷正確率、各路段明細、各類活動預測誤差、人從哪裡來、活動日、進站暴增前 100 名（活動表預設顯示大巨蛋演唱會，② 選活動可切換）
  5. 限制
- **簡報用文字**：[`docs/簡報_第05章_從預測到調度.md`](docs/簡報_第05章_從預測到調度.md)
- **工作紀錄**：[`docs/PROCESS_LOG.md`](docs/PROCESS_LOG.md)（做法、更正、誤差測試）。

## 結果（`src/v2/forecast_segments.py`，2026/1–10 每一天）

| 日子 | 天數 | 路段人數誤差 | 班次判斷方向一致 主模型／＋活動 | 需要加開（線×時） | 漏掉 主模型／＋活動 | 多加開 ＋活動 |
|---|---|---|---|---|---|---|
| 一般日 | 142 | 4.9% | 99.7%／99.5% | 42 | 38／29 | 43 |
| 國定假日 | 21 | 11.3% | 96.3%／96.4% | 50 | 48／23 | 23 |
| 颱風停班 | 4 | 23.4%（組員颱風模型；換模型前 41.1%） | 100%／100% | 0 | 0 | 0 |
| 有大型活動 | 137 | 6.6% | 96.5%／97.2% | 625 | 594／285 | 190 |

班次判斷 = 每條線每小時「加開 N 班／照平常／少開 N 班」；「方向一致」只比加開、照平常、少開三類，不比班數。少開的下限：颱風停班日最少每 12 分鐘一班（參考 2026 年巴威颱風北捷公告，不是固定規則），其他日子最少保留原本班距的兩倍（最疏 12 分鐘）。班表基準：上班日用平日班表；週末、國定假日和颱風停班日（即使是平日）用週日（假日）班表。

- 颱風停班：預測用組員的颱風模型（前一晚），路段人數誤差 23.4%。從週日班表開始減、最少保留每 12 分鐘一班；颱風停班日不看「不到平常 6 成」的條件，兩邊都判少開的 432 格，班數 99.5% 相同（多半被 12 分鐘下限卡住），所以方向一致 100% 不代表預測準。7/11、10/23 預測 0 人的高架與平面段標成「預計停駛」（預測 36 個線×時有停駛，其中 27 個實際也停駛；實際停駛 37 個）。
- 國定假日：照週日（假日）班表、跟平常週日比，大多「照平常」；少開集中在除夕。兩邊都判少開的 91 格班數全部相同。
- 大型活動：該加開的 625 個線×時，主模型只抓到 31 個；加上活動分析抓到 340 個，代價是多加開 190 個。颱風過後的 7/12、7/13 不另外分類，因為兩天都有大巨蛋演唱會，算在這組。
- 一般日：照平常就夠，預測的價值集中在特殊日（對應報告研究問題 2）。

起訖習慣只用 2024/9–10（比所有測試日早）；活動多出的人只用該場之前的同類活動；班距依平常日校正（`calibrate_headway.py`）。

## 活動分析準不準（照時間順序，每一場只用之前的同類活動來猜）

| 活動 | 誤差（分平日假日＋開始時間） | 照平常準備 |
|---|---|---|
| 小巨蛋演唱會 | 17.9% | 35.7% |
| 大巨蛋棒球（晚場／日場） | 17.6%／17.9% | 28.9%／30.0% |
| 大巨蛋演唱會 | 22.8% | 37.8% |
| 南港展覽館（民眾展／商展） | 19.4%／20.2% | 32.5%／29.9% |
| 2023 台灣燈會 | 18.1% | 38.7% |

## 資料夾

| 路徑 | 內容 |
|---|---|
| `src/v2/surge_scan.py` | 實際資料的前 N 大暴增，標上事先知道的原因 |
| `src/v2/build_flows.py` | 路網、最短路徑、路段（與 `../颱風誤差改善` 共用，這裡是複本） |
| `src/v2/flows_daily.py` | 46 個月的起訖資料 → 每天每個路段每小時的人數（`data/processed/flows/`） |
| `src/v2/event_flows.py` | 各類活動哪一段變擠 → `deliverables/event_flows/*.csv` |
| `src/v2/event_flows_check.py`、`dome_scale_check.py`、`event_flows_improve.py` | 誤差測試 |
| `src/v2/calibrate_headway.py` | 班距表依平常日校正 → `deliverables/event_flows/line_headway_cal.csv`（頁面與班次判斷都用這份） |
| `src/v2/forecast_segments.py` | 主模型預測 → 路段負載 → 班次建議與驗證 → `results/v2/segment_forecast_*.csv`、`deliverables/event_flows/line_plan.csv` |
| `src/v2/model_days.py` | 主模型每天的預測（`../颱風誤差改善/site/data/days.json`）→ `deliverables/event_flows/model_days.csv` |
| `src/v2/build_standalone.py` | 把頁面與資料包成一個離線 HTML |
| `src/v2/dataset.py`、`download_months.py` | 共用的複本（場館對照、下載） |
| `data/external/events/` | 場館行事曆、大稻埕煙火、全市活動（燈會、白晝之夜、同志遊行…，附來源） |
| `data/external/calendar/`、`data/geo/` | 日曆、車站座標與路線 |
| `deliverables/event_flows/` | 頁面與資料表；`line_capacity.csv`（每班車載客量）、`line_headway.csv`（班距，47/60 筆是估計值） |

## 重現步驟

```powershell
python -m pip install -r requirements.txt
python src/v2/flows_daily.py 202301 202302 ... 202610   # 每月下載約 300 MB 再刪掉，46 個月約 6–8 小時（已有結果在 data/processed/flows/）
python src/v2/event_flows.py                            # 約 10 分鐘
python src/v2/event_flows_check.py
python src/v2/model_days.py                              # 主模型每天的預測（讀 ../颱風誤差改善/site/data/days.json）
python src/v2/calibrate_headway.py                       # 班距依平常日校正
python src/v2/forecast_segments.py                       # 預測 → 路段 → 班次（讀 ../颱風誤差改善 的 2024/9–10 原始 OD 與 hourly_2026-*.json），約 3 分鐘
python src/v2/build_standalone.py                       # 產生離線頁面
```

**缺少的檔案**：`surge_scan.py`、`dome_scale_check.py` 需要 `data/processed/model_table_v3.pkl`（`event_flows.py` 已改讀 `station_entries.csv.gz`），搬資料夾時沒有複製。到 `../颱風誤差改善` 重建：`python src/v2/dataset.py --ev-rule all --wx-proxy --out model_table_v3.pkl`，再複製到這裡的 `data/processed/`。

**GitHub 上沒有放的大檔**（在本機重算或另外取得）：`data/processed/`（`flows/`、`flows_exit/` 約 410 MB、`station_entries.csv.gz` 21 MB）、`data/raw/teammate_predictions/pred_2026.csv`（31 MB，來源：組員 GitHub ty_mrt_pt 的 typhoon-methods 分支 `deliverables/model_results_v2/predictions/`）、`results/v2/*.pkl`。離線頁面 `deliverables/event_flows/活動日捷運路段人流.html` 已包含所有需要的資料，不需要這些檔案就能打開。

## 限制

- 是過去活動的平均，不是預報；同類活動規模差很多，頁面附「範圍」與「幾成場次變擠」。
- 路線用最短路徑推算；資料只到每小時，散場常集中在 10–20 分鐘，頁面預設「集中 15 分鐘、每班車算到滿載 80%」。
- 班距多數是估計值，北捷正式班表（政府資料開放平臺「路線發車班距頻率」或 TDX）取得後替換 `line_headway.csv`。
- 還沒有：結束時間（散場時間單獨移動）、其他場地（台北流行音樂中心、林口、新莊、臺北田徑場、和平籃球館）、月台與閘門擁擠。
