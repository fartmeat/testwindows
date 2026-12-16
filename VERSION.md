# 校園人生模擬器｜網頁完整版 full

**版本：v2.3（2026-12-16）**

## 版本紀錄

| 版本 | 日期 | 內容 |
|---|---|---|
| v1 | 12/13 | 4 週 Demo：選課＋3 週行動＋3 個事件（Render 上目前跑的是這版） |
| v2 | 12/14 | 16 週、平時表現取代讀書時數、期中期末、政大 GPA、5 種結局 |
| v2.1 | 12/14 | 每週平日＋週末兩回合、每回合有機率觸發事件（一週最多一次） |
| v2.2 | 12/14 | 選課可超支抽籤、第 2 週加簽、學分不足遞補 |
| **v2.3** | 12/15 | 每週生活費、10 種結局＋「差一點就達成」、紅綠變化提示、進度條動畫、事件增為 9 個、平衡調整 |

## 給負責部署的組員（Render）

1. 把這個壓縮檔裡 `campus_life_sim/` **裡面的所有檔案**覆蓋到 GitHub repo 的根目錄（`app.py` 要在 repo 最上層）。
2. **保留 repo 裡原本為 Render 加的設定**（例如 `render.yaml`、`Procfile`、`requirements.txt` 裡多加的 `gunicorn`）。本包的 `requirements.txt` 只有 `flask`、`pytest`，如果覆蓋後少了 `gunicorn`，請加回去。
3. push 之後 Render 會自動重新部署，打開網站首頁應該寫「16 週」而不是「第 2～4 週」。
4. 建議：`game/config.py` 的 `SECRET_KEY` 目前是固定字串，正式上線可以改成讀 Render 的環境變數。

## 本機執行

- Windows：雙擊 `start_game.bat`
- Mac：終端機輸入 `bash `（後面有空格），把 `start_game.command` 拖進去，按 Enter
- 網址：http://127.0.0.1:8000
- 測試：`python -m pytest -q`（12/15 結果：217 passed）
