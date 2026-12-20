# 交大空教室導航

在交大光復校區的地圖上點出你在哪一棟，選星期幾、第幾節起、要用幾節、幾個人，程式列出符合條件的空教室：附走過去要多久、可以用到幾點，可以切換「由近到遠」或「可以用最久」排序；點一間就畫出走過去的路線。也可以排「中間要去好幾棟」的最短順序。

## 安裝

需要 Python 3.10 以上。

```
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

Windows 把 `.venv/bin/` 換成 `.venv\Scripts\`。下面的指令都以 `.venv/bin/python` 為例。

## 執行

在這個資料夾裡執行：

| 指令 | 做什麼 |
|---|---|
| `.venv/bin/python main.py` | 開視窗 |
| 在 Finder 雙擊 `開啟空教室導航.command` | 同上（macOS） |
| `.venv/bin/python main.py --smoke` | 不開視窗，跑一遍三個功能就結束 |
| `.venv/bin/python benchmark.py` | 效能比較（約 40 秒），結果寫進 `results/` |
| `.venv/bin/python -m unittest discover -s tests` | 跑全部測試 |
| `.venv/bin/python tools/take_screenshots.py` | 自動操作畫面，截圖存到 `screenshots/` |


### 開視窗時出現 `Could not find the Qt platform plugin`

macOS 有時會把 `.venv` 裡的檔案標成「隱藏」，Qt 會跳過隱藏檔。執行一次：

```
chflags -R nohidden .venv
```

## 資料（`data/`）

主程式只讀 `data/` 裡的檔案，不連網。這些檔由三支工具產生：

1. `python tools/fetch_timetable.py 1151`：從交大課程時間表抓 115 學年第 1 學期全部課程 → `data/courses_raw.csv`（每次請求間隔 0.7 秒；抓過的存在 `tools/cache/`，重跑不會再抓）。
2. `python tools/fetch_osm.py`：從 OpenStreetMap 抓光復校區的道路和大樓輪廓 → `data/osm_campus.json`。
3. `python tools/build_data.py`：只取光復校區 `[GF]`，配上 `data/buildings.csv` 的大樓代碼和 `osm_campus.json` 的道路，產生下面四個 CSV 和畫地圖用的 `map_shapes.json`。

找路用的地圖沿著真實道路：OSM 的步道、樓梯、車道，路口是點，兩個路口之間的一整段路是一條邊（秒數＝實際長度 ÷ 1.2 公尺/秒，樓梯 × 1.5）。每棟大樓一個點，放在大樓輪廓中心，接到離輪廓最近的路口；教室接在自己大樓的點上，一樓 20 秒、每多一層加 18 秒。室內是估計值。教室容量用「在這間上課的課程人數上限最大值」估計（不限人數的改用修課人數）。單週、雙週課一律當每週上。

| 檔案 | 內容 |
|---|---|
| `nodes.csv` | 地圖上的點：`node_id,building,floor,x,y,kind`（kind：path＝路口、building＝大樓、room＝教室；x、y 是全校共用的公尺座標） |
| `edges.csv` | 走得通的路：`a,b,cost`（cost 是步行秒數） |
| `rooms.csv` | 教室：`room_id,building,floor,capacity,node_id,capacity_estimated` |
| `occupancy.csv` | 上課時段：`room_id,day,start_period,end_period,course`（節次直接寫課程網上的代碼，例如 `n`、`5`） |
| `pois.csv` | 手選的餐廳、自習區（名稱、類別、經緯度，取自 OSM）；當成地圖上的點，可以當出發點或多站行程的一站 |
| `map_shapes.json` | 只給畫面用：大樓輪廓、道路形狀、每條邊沿路的折線（沒有這檔就只畫點和線） |

載入時會檢查：每條路的秒數不能比直線估計值小、每個點都走得到、教室和地圖對得上、節次代碼認得。有錯會寫出哪個檔第幾列。

## 程式結構

```
main.py          啟動
benchmark.py     效能比較
src/
  structures.py  Stack、Queue、MinHeap（自己實作）
  sorting.py     merge sort、binary search（迴圈版、遞迴版）
  models.py      節次、Building、Room、Timetable（判斷教室空不空）
  graph.py       CampusGraph（adjacency list）、A* 估計值、資料檢查
  loader.py      讀 CSV（全專案只有這支讀 data/）
  pathfinding.py Dijkstra（heap、線性找最小）、A*、找最近目標
  tour.py        多站順序：暴力列舉、貪婪法、Held-Karp
  service.py     Navigator：三個功能的入口
  synthetic.py   效能比較用的合成資料
  gui.py         PyQt6 介面
tools/           抓課表、轉資料、截圖（主程式不依賴）
tests/           unittest
```

核心演算法全部自己寫，不用 `heapq`、`sorted`、`min`、`max`、`itertools` 等；`tests/test_rules.py` 會自動檢查。

## 來源與 AI 使用

- 課表資料：國立陽明交通大學課程時間表 timetable.nycu.edu.tw，115 學年第 1 學期，2026-12-14 抓取。
- 大樓位置、輪廓、校內道路：OpenStreetMap（© OpenStreetMap contributors，ODbL），2026-12-14 查詢，記在 `data/buildings.csv`、`data/osm_campus.json`；程式地圖左下角有標示。
- `structures.py`、`merge_sort` 沿用自本組先前的塔防專題。
- AI 工具：Claude Code（Anthropic）。用途寫在報告第 11 節。
