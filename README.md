# 校園人生模擬器｜SPEC v2.2

這是大學小組期末專案，目前在 `../SPEC_demo.md` 的基礎上，完成
`../SPEC_v2.md` 第 1～6 節、`../SPEC_v2_1.md` 第 1～8 節，並完成 `../SPEC_v2_2.md` 第 1～7 節：選課抽籤與第 2 週加簽。
第 1 週選課可以超過 100 點；學分與必修仍要合法。超支會增加選修落選風險，必修保證選上。
抽籤結果公布後，第 2 週先完成加簽事件與加簽，再進週末。第 3～7、9～15 週各有平日、週末兩回合。
平日有 40% 機率觸發事件；若尚未發生事件，週末有 50% 機率觸發。每週最多一個事件，未觸發就直接前進。
第 8 週顯示期中考分數、等第及期中 GPA；第 16 週顯示期末考分數，按「查看成績單」後顯示結局、成績單與課程真相。
進入考試週時壓力增加 10；體力歸零或壓力滿值仍會提早結束。
結局依序判定為保健中心常客、壓力爆表、暑修預定、書卷獎候選人或平安度過。危機結局不顯示成績單。

本次只更新 `full/`；同層的 `skeleton/` 維持 v1 四週 Demo，供組員練習 TODO。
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
..\..\.project_envs\campus_demo_py311\Scripts\python.exe -m flask --app app run --port 8000 --debug
```

用瀏覽器開啟終端機顯示的網址，預設為 `http://127.0.0.1:8000/`。
結束伺服器時，在終端機按 `Ctrl+C`。
環境建立與套件安裝只需做一次，之後啟動遊戲只要執行：

```text
..\..\.project_envs\campus_demo_py311\Scripts\python.exe -m flask --app app run --port 8000 --debug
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
3. 按「確認送出課表」後看抽籤結果，再按「進入第 2 週」。超支只顯示警告，不阻擋送出。
4. 第 2 週先選加簽事件，再對目前未修的選修申請加簽；每門限一次。按「結束加退選」，不足 12 學分會自動從原本勾選的課遞補，再進週末。
   第 3 週起，平日可選認真上課、翹課補眠或課後打工；週末可選讀書、打工、出去玩或睡一整天。觸發事件時再選回應。
5. 平時表現初始 60，範圍 0～100；認真上課增加 4、週末讀書增加 6。週末行動及可能的事件都完成後，才結算一次課業負擔並扣 4。
6. 第 8、16 週沒有日常行動與事件；期中按「繼續」進入第 9 週，期末按「查看成績單」進入結局。
7. 結局頁顯示結局卡、成績單與真相揭曉；危機結局略過成績單。按「再玩一次」回到開始畫面。

勾選後必須重新按「試算」才會更新畫面的合計與送出狀態。
即使直接送出表單，後端也會重新驗證課表、階段與選項門檻。
結局前只呈現評價值；結局揭曉已選課的真實屬性，較高用綠字，較低用紅字。

## 檔案地圖

| 檔案 | 負責的事情 |
|---|---|
| `app.py` | 收表單、呼叫引擎、保存 session、選用引擎指定的模板與轉址 |
| `start_game.command` | Mac 雙擊入口，自動建立 Mac 專用環境及開啟遊戲 |
| `start_game.bat` | Windows 雙擊入口，使用專案外的共用虛擬環境 |
| `launcher.py` | 啟動本機伺服器並開啟瀏覽器，已啟動時直接開啟頁面 |
| `requirements.txt` | 列出 Flask 與 pytest 兩項直接依賴 |
| `pytest.ini` | 設定 pytest 的專案匯入路徑 |
| `README.md` | 安裝、操作、測試與修改說明 |
| `game/__init__.py` | 宣告遊戲套件 |
| `game/config.py` | 集中數值平衡、路徑、行動定義與開發金鑰 |
| `game/models.py` | 定義資料類別、階段列舉、效果套用與字典轉換 |
| `game/courses.py` | 讀課程、檢查資料、產生評價與計算成本 |
| `game/registration.py` | 驗證學分、必修與代號；預算超支只警告 |
| `game/enrollment.py` | 抽籤機率、加簽事件、單門加簽、遞補與相關頁面資料 |
| `game/actions.py` | 執行行動、課業負擔與結果文字 |
| `game/events.py` | 讀事件、抽事件、門檻檢查、套用選項與備用事件 |
| `game/grades.py` | 每科考試、總成績、等第、學分加權 GPA 與一般四捨五入 |
| `game/engine.py` | 管理階段、危機、開局、流程協調與頁面資料 |
| `game/ending.py` | 依序判定五種結局，整理行動稱號、成績單與課程真相 |
| `data/courses.json` | 規格指定的 8 門課程及真實屬性 |
| `data/events.json` | 3 個事件、出現週次、權重與選項 |
| `templates/base.html` | 共用版面、六項狀態與上一步訊息 |
| `templates/start.html` | 開始新學期的首頁 |
| `templates/registration.html` | 課程評價、勾選、試算與送出 |
| `templates/lottery_result.html` | 抽籤結果、目前學分及進入第 2 週按鈕 |
| `templates/add_drop.html` | 固定加簽事件、可加簽課程與結束加退選按鈕 |
| `templates/week_action.html` | 每週行動與金錢不足提示 |
| `templates/week_event.html` | 本週事件與選項門檻提示 |
| `templates/midterm.html` | 期中考分數、學分、等第、期中 GPA 與繼續按鈕 |
| `templates/final.html` | 期末考分數與查看成績單按鈕 |
| `templates/ending.html` | 結局名稱與描述、稱號、最終數值、成績單、真相揭曉與重玩 |
| `static/style.css` | 頁面、表格、進度條及窄螢幕樣式 |
| `tests/test_courses.py` | 課程資料、評價與成本測試 |
| `tests/test_registration.py` | 選課成功、超支警告、學分與必修測試 |
| `tests/test_enrollment.py` | 抽籤、加簽、遞補、存檔、表單與開局卡死回歸測試 |
| `tests/test_events.py` | 壞資料、備用事件、門檻與選項測試 |
| `tests/test_engine.py` | 模型、流程、危機、結局與 Flask 表單測試 |
| `tests/test_v2.py` | 平時表現、考試週壓力、繼續流程、進度條與存檔相容處理 |
| `tests/test_grades.py` | 等第邊界、公式、四捨五入、GPA、存檔與考試頁面測試 |
| `tests/test_ending.py` | 五種結局、優先順序、危機隱藏成績及真相揭曉測試 |
| `tests/test_actions.py` | 回合行動、金錢限制、每週結算及危機中止測試 |
| `tests/test_balance.py` | 平衡玩法門檻、金錢退路及真實引擎模擬測試 |
| `tests/test_launcher.py` | 啟動器的遊戲辨認與瀏覽器失敗處理測試 |
| `scripts/verify_grades.py` | 固定 seed，平日 attend、週末 sleep，列印完整學期成績與結局 |
| `scripts/balance_check.py` | 六種玩法各跑 100 個 seed，輸出結局次數及平均 GPA |
| `DECISIONS.md` | 規格未明定的決定、理由與實際驗收輸出 |

## 我想改什麼，要去哪裡改？

| 想改的內容 | 修改位置 |
|---|---|
| 數值平衡、初始狀態、課業負擔 | `game/config.py` |
| 加新課程 | `data/courses.json` |
| 加新事件 | `data/events.json` |
| 加新行動 | `game/config.py` 的 `TURNS`，在對應回合填行動 id、名稱、category 與效果；id 不可重複 |
| 調整週數 | `game/config.py` 的 `LAST_WEEK`；同步檢查 `MIDTERM_WEEK`、`FINAL_WEEK` |
| 調整考試週 | `MIDTERM_WEEK`、`FINAL_WEEK` 及 `game/engine.py` 的 `SPECIAL_WEEKS` |
| 加新結局 | `game/ending.py` 的 `ENDING_RULES` |
| 改畫面 | `templates/` 與 `static/style.css` |

事件只在 JSON 指定的週次出現；擲骰觸發卻沒有候選事件或事件檔損壞時，才使用備用事件。未觸發不顯示事件頁。
新增事件的效果及門檻只能使用六項玩家數值，效果為整數、門檻為非負整數。
事件的 `weight` 可省略，預設為 1；不能使用零、負數或無法抽籤的非有限數字。

## 規格未明定的補充決定

- `final_proj` 直接作為專案根目錄，不另外建立 `campus_sim/`。
- 尚未開始時是第 0 週；新局產生種子，課程評價只在開局時抽一次。
- 試算的勾選內容保存在 `selected_ids`；`player.course_ids` 只保留確定選上的課。
- 不存在或重複的課程代號會被拒絕；後端不替偽造的表單自動補必修。
- 原始課程載入後暫用真實值填入評價欄位，開局立即產生誤差後才顯示。
- `load_events()` 遇到檔案錯誤時回傳空清單，由 `pick_event()` 提供 Fallback。
- 同一週以事件代號固定事件；若該事件資料消失，改用備用事件。
- 每次行動、事件或每週結算套用效果後都檢查危機；發生危機就立即停止後續流程。
- 同時體力歸零與壓力滿值時，優先顯示體力危機。
- 結果訊息顯示限制範圍後的實際淨變化；週末結束時另附課業負擔，進入考試週則顯示考試訊息。
- 第 2、3 個事件補上代號與內文，出現週次採 2～4、權重採 1。
- 第 0 週的儀表板同樣顯示初始狀態；所有表單完成後轉址回首頁。

系排、停修、雙輔轉與圖鑑仍未實作。
已完成考試、GPA、結局成績單及真相揭曉；沒有 localStorage、帳號或資料庫。

## v2.2 目前的範圍與存檔

- 考試週不執行日常行動，因此不套用日常課業負擔或平時表現扣分。
- 壓力與成績只在進入考試週時處理，重新整理與繼續按鈕不會重算。
- 現有事件週次已涵蓋第 2～7、9～15 週；本次成績實作沒有修改 data/。
- SPEC v2 第 7 節的其餘事件規則不在本次成績實作範圍。
- 舊版 session 若無法還原為新資料結構，會提示重新開局；不移植舊版數值。
- `skeleton/` 與原有分享 ZIP 維持 v1，不在本次更新範圍。

新增的成績字典會一併存入 session，舊存檔若沒有成績字典則使用空字典。
詳細的四捨五入、缺少分數與考試壓力順序，請見 `DECISIONS.md`。
在 full/ 使用專案 Python 執行 `python scripts/verify_grades.py`，可以重現記錄中的完整學期輸出。

## 執行環境與原始碼分開存放

本機共用環境放在工作區的 `.project_envs/campus_demo_py311/`，位於 `final_proj/` 外。
Flask 和 pip 的第三方套件自帶 JavaScript，因此不把虛擬環境混入專案原始碼。
舊環境與原本的損壞環境備份保存在同層的 `.project_envs/backups/`，未刪除。
啟動器會優先使用共用環境；若別台電腦已有本地 `.venv`，也可使用該環境。


## Mac 雙擊啟動

組員需先安裝完整的 Python 3.11 以上版本，可從 https://www.python.org/downloads/macos/ 取得。
不要把 Windows 的虛擬環境複製到 Mac。

1. 完整解壓縮分享包，保留 `full/`、`skeleton/` 裡的檔案結構。
2. 要試玩完整版，開啟 `full/`，雙擊 `start_game.command`。
3. 首次啟動會自動建立 Mac 專用環境，再安裝 requirements.txt，需要網路。
4. 成功後會自動開啟瀏覽器。保持啟動視窗開著，按 `Ctrl+C` 可以停止。

Mac 環境位於 `~/Library/Application Support/CampusSim/mac-python/`，兩版共用，
不依賴目前這台 Windows 電腦上的 `.project_envs`，也不會在遊戲原始碼中加入第三方套件。
`skeleton/` 的啟動檔相同，但骨架功能仍須完成 TODO；試玩請先使用 `full/`。

分享用的 `campus_demo_mac.zip` 已為 `.command` 設定 Unix 可執行權限。
若另行壓縮或複製導致權限遺失，請在 Mac 終端機輸入 `chmod +x `（最後有空白），
把 `start_game.command` 拖進終端機補上路徑，再按 Enter；之後即可雙擊。
若 macOS 顯示安全性攔截，請保留完整提示供判斷，不要把它當作單純的檔案權限問題。

找不到 Python 時，啟動器會停下來顯示安裝網址；套件安裝失敗時，也會保留訊息。
如果出現憑證錯誤，請先完成官方 Python 安裝附帶的憑證設定，再重試，不要停用 HTTPS 驗證。
目前已在 Windows 使用 Bash 驗證腳本語法及模擬流程，尚未進行 Mac 實機雙擊驗證。

## 重現成績與平衡檢查

在 full/ 使用同一個 Python 環境執行：

```text
python scripts/verify_grades.py
python scripts/balance_check.py
```

成績腳本保留 seed 123、原本五門課及事件最後一個可選選項。加簽事件選「隨緣就好」，直接結束加退選；
第 2 週只有週末 sleep，之後平日 attend、週末 sleep，合計 attend 12 次、sleep 13 次。

平衡腳本每種玩法使用 seed 0～99，共 600 局。每局枚舉必修加選修的所有學分合法組合，
以 random.Random(seed) 挑一張，再正式送出選課、抽籤。沒有固定課表或直接設定課表的捷徑。
加簽事件選第一個選項，按課表順序對所有抽籤落選課申請加簽，再結束加退選；一般事件選第一個可選選項。
輸出各結局次數、平均 GPA、平均落選門數及發生遞補的局數。
平均 GPA 只計完成學期、沒有危機的樣本，並列出有效樣本數。

實際輸出及補充決定記錄於 DECISIONS.md 的「v2.2」段落；較早版本的段落保留為歷史紀錄。
遞補課程會在結局真相表的課名旁以灰字標示「（遞補）」，提早不揭露真實屬性。

新增 selected_ids、lottery_results、add_bonus、add_event_done、add_attempted、assigned_ids 隨 session 保存；
舊存檔缺少欄位時使用空清單、空字典、0.0 或 False，不倒推先前的抽籤結果。
沒有退選、其他第 2 週特殊事件、能力或心情加成，也沒有新增 UI 美化。
行動稱號仍依 category 計數；平手順序為 study、work、social、rest。
