# 校園人生模擬器｜Demo 完整版

這是大學小組期末專案的 Demo，依照 `../SPEC_demo.md` 實作。
第 1 週用 100 點選課，第 2～4 週每週選一個行動，再回應一個隨機事件。
第 4 週事件結束後顯示 Demo 結局卡；體力歸零或壓力滿值則提早結束。

本資料夾是 `full/` 完整版；同層的 `skeleton/` 提供組員練習實作 TODO。
只使用 Python 3.11 以上、Flask、pytest 與 Python 標準函式庫。
所有互動都用 HTML 表單，沒有 JavaScript、帳號或資料庫。

## Windows 安裝與執行

這台電腦已建立環境，可以直接雙擊 `start_game.bat`：

- 自動使用專案外的共用 Python 環境，並開啟預設瀏覽器。
- 啟動視窗要保持開啟；關閉視窗或按 `Ctrl+C` 就會停止遊戲。
- 重複啟動時，若本機已有遊戲在執行，就只開啟遊戲頁面。
- 若顯示缺少環境或套件，再依照下方步驟安裝。

先開啟終端機，進入這份 README 所在的 `final_proj/full/`。
這台電腦使用完整安裝的 Python 3.11 建立環境；以下指令不必啟用 PowerShell 腳本：

```text
py -3.11 -m venv ..\..\.project_envs\campus_demo_py311
..\..\.project_envs\campus_demo_py311\Scripts\python.exe -m pip install --use-feature=truststore --upgrade pip
..\..\.project_envs\campus_demo_py311\Scripts\python.exe -m pip install -r requirements.txt
..\..\.project_envs\campus_demo_py311\Scripts\python.exe -m flask --app app run --debug
```

用瀏覽器開啟終端機顯示的網址，預設為 `http://127.0.0.1:5000/`。
結束伺服器時，在終端機按 `Ctrl+C`。
環境建立與套件安裝只需做一次，之後啟動遊戲只要執行：

```text
..\..\.project_envs\campus_demo_py311\Scripts\python.exe -m flask --app app run --debug
```

使用 `python.exe -m pip` 與 `python.exe -m flask`，可以確保使用本專案指定的共用環境，
不會誤用電腦上指向舊版 Python 的 `pip` 或 `flask` 啟動器。
首次更新 pip 時使用 Windows 系統憑證，避免舊版 pip 的憑證庫無法驗證下載連線。
如果要重建環境，先用 `py -3.11 --version` 確認 Python 可用。
`game/config.py` 中的 `SECRET_KEY` 是開發範例，正式上線要改掉。

## 跑測試

在 `full/` 的終端機執行，不必先啟用虛擬環境：

```text
..\..\.project_envs\campus_demo_py311\Scripts\python.exe -m pytest
```

若已自行啟用虛擬環境，也可以直接執行 `pytest`。
`pytest.ini` 只設定測試匯入路徑，讓直接執行 `pytest` 也找得到 `game`。
遊戲測試涵蓋課程成本與評價、選課限制、事件資料與門檻、
危機、結局稱號、session 還原及從首頁玩到結局的 Flask 表單流程。
缺少事件檔的測試使用不存在的暫存路徑，不刪除原始資料。

## 操作方式

1. 按「開始新學期」，取得本局固定的學長姐評價。
2. 勾選課程；必修已勾選且不能取消。按「試算」檢查點數與學分。
3. 課表通過後按「確認送出課表」，進入第 2 週。
4. 每週選一個行動，再選一個事件回應。無法選的按鈕會顯示原因。
5. 看 Demo 結局卡，按「再玩一次」回到開始畫面。

勾選後必須重新按「試算」才會更新畫面的合計與送出狀態。
即使直接送出表單，後端也會重新驗證課表、階段與選項門檻。
課程表與結局卡只呈現評價值，不揭露真實屬性。

## 檔案地圖

| 檔案 | 負責的事情 |
|---|---|
| `app.py` | 收表單、呼叫引擎、保存 session、選用引擎指定的模板與轉址 |
| `start_game.bat` | Windows 雙擊入口，使用專案外的共用虛擬環境 |
| `launcher.py` | 啟動本機伺服器並開啟瀏覽器，已啟動時直接開啟頁面 |
| `requirements.txt` | 列出 Flask 與 pytest 兩項直接依賴 |
| `pytest.ini` | 設定 pytest 的專案匯入路徑 |
| `README.md` | 安裝、操作、測試與修改說明 |
| `game/__init__.py` | 宣告遊戲套件 |
| `game/config.py` | 集中數值平衡、路徑、行動定義與開發金鑰 |
| `game/models.py` | 定義資料類別、階段列舉、效果套用與字典轉換 |
| `game/courses.py` | 讀課程、檢查資料、產生評價與計算成本 |
| `game/registration.py` | 驗證預算、學分、必修與課程代號 |
| `game/actions.py` | 執行行動、課業負擔與結果文字 |
| `game/events.py` | 讀事件、抽事件、門檻檢查、套用選項與備用事件 |
| `game/engine.py` | 管理階段、危機、開局、流程協調與頁面資料 |
| `game/ending.py` | 決定 Demo 稱號並整理結局卡 |
| `data/courses.json` | 規格指定的 8 門課程及真實屬性 |
| `data/events.json` | 3 個事件、出現週次、權重與選項 |
| `templates/base.html` | 共用版面、六項狀態與上一步訊息 |
| `templates/start.html` | 開始新學期的首頁 |
| `templates/registration.html` | 課程評價、勾選、試算與送出 |
| `templates/week_action.html` | 每週行動與金錢不足提示 |
| `templates/week_event.html` | 本週事件與選項門檻提示 |
| `templates/ending.html` | 稱號、最終數值、課表、危機原因與重玩 |
| `static/style.css` | 頁面、表格、進度條及窄螢幕樣式 |
| `tests/test_courses.py` | 課程資料、評價與成本測試 |
| `tests/test_registration.py` | 選課成功、超支、學分與必修測試 |
| `tests/test_events.py` | 壞資料、備用事件、門檻與選項測試 |
| `tests/test_engine.py` | 模型、流程、危機、結局與 Flask 表單測試 |
| `tests/test_launcher.py` | 啟動器的遊戲辨認與瀏覽器失敗處理測試 |

## 我想改什麼，要去哪裡改？

| 想改的內容 | 修改位置 |
|---|---|
| 數值平衡、初始狀態、課業負擔 | `game/config.py` |
| 加新課程 | `data/courses.json` |
| 加新事件 | `data/events.json` |
| 加新行動 | `game/config.py` 的 `ACTIONS`，填名稱與效果 |
| 延長週數 | `game/config.py` 的 `DEMO_LAST_WEEK` |
| 加特殊週，例如期中考 | `game/engine.py` 的 `SPECIAL_WEEKS`；完整版再補對應階段與處理流程 |
| 加新結局 | `game/ending.py` 的 `ENDING_RULES` |
| 改畫面 | `templates/` 與 `static/style.css` |

延長週數後，現有事件仍只在 JSON 指定的週次出現；沒有符合事件的週次會用備用事件。
新增事件的效果及門檻只能使用六項玩家數值，效果為整數、門檻為非負整數。
事件的 `weight` 可省略，預設為 1；不能使用零、負數或無法抽籤的非有限數字。

## 規格未明定的補充決定

- `final_proj` 直接作為專案根目錄，不另外建立 `campus_sim/`。
- 尚未開始時是第 0 週；新局產生種子，課程評價只在開局時抽一次。
- 試算的勾選內容暫存在選課階段的 `player.course_ids`，重整後仍保留。
- 不存在或重複的課程代號會被拒絕；後端不替偽造的表單自動補必修。
- 原始課程載入後暫用真實值填入評價欄位，開局立即產生誤差後才顯示。
- `load_events()` 遇到檔案錯誤時回傳空清單，由 `pick_event()` 提供 Fallback。
- 同一週以事件代號固定事件；若該事件資料消失，改用備用事件。
- 行動與課業負擔各套用一次效果就檢查危機；危機一旦觸發，之後壓力下降也不撤銷。
- 同時體力歸零與壓力滿值時，優先顯示體力危機。
- 結果訊息顯示限制範圍後的實際淨變化；行動訊息包含課業負擔。
- 第 2、3 個事件補上代號與內文，出現週次採 2～4、權重採 1。
- 第 0 週的儀表板同樣顯示初始狀態；所有表單完成後轉址回首頁。

期中考、GPA、系排、成績、停修、雙輔轉、真實屬性揭曉、多重結局與圖鑑
都只有對應的擴充點註解，尚未實作。也沒有 localStorage、帳號或資料庫。

## 執行環境與原始碼分開存放

本機共用環境放在工作區的 `.project_envs/campus_demo_py311/`，位於 `final_proj/` 外。
Flask 和 pip 的第三方套件自帶 JavaScript，因此不把虛擬環境混入專案原始碼。
舊環境與原本的損壞環境備份保存在同層的 `.project_envs/backups/`，未刪除。
啟動器會優先使用共用環境；若別台電腦已有本地 `.venv`，也可使用該環境。

