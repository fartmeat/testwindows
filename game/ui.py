"""畫面用的小工具：把訊息裡的數值變化標上紅綠色。"""

import re

from markupsafe import Markup, escape

from . import config

# 這些數值越低越好，增加時要顯示紅色。
LOWER_IS_BETTER = {"stress"}

_LABEL_TO_KEY = {label: key for key, label in config.STAT_LABELS.items()}
# 例如「體力 -6」「壓力 +10」；長的名稱先比對，避免被短名稱截斷。
_PATTERN = re.compile(
    "(" + "|".join(re.escape(label) for label in sorted(_LABEL_TO_KEY, key=len, reverse=True))
    + r") ([+-]\d+)"
)


def is_good_change(key: str, value: int) -> bool:
    """判斷一個變化對玩家是好是壞。"""
    return value < 0 if key in LOWER_IS_BETTER else value > 0


def colorize_message(text: str) -> Markup:
    """先跳脫 HTML，再把「名稱 ±數字」包成有顏色的標籤。"""
    def wrap(match: re.Match) -> str:
        label, raw = match.group(1), match.group(2)
        css = "up" if is_good_change(_LABEL_TO_KEY[label], int(raw)) else "down"
        return f'<span class="delta {css}">{label} {raw}</span>'

    return Markup(_PATTERN.sub(wrap, str(escape(text or ""))))


BAR_KEYS = ("stamina", "stress", "mood", "coursework")
NUMBER_KEYS = ("money", "ability")  # 沒有上限，用數字顯示（v2.7）


def bar_values(player) -> dict[str, int]:
    """取出狀態列的數值（條和數字都算），存進 session 供下一頁比較。"""
    return {key: getattr(player, key) for key in BAR_KEYS + NUMBER_KEYS}


def bar_view(player, previous: dict | None) -> list[dict]:
    """比較上一頁與這一頁的數值，算出每條要從哪裡動到哪裡。"""
    previous = previous or {}
    bars = []
    for key in BAR_KEYS:
        value = getattr(player, key)
        before = previous.get(key, value)
        delta = value - before
        bars.append({
            "key": key, "label": config.STAT_LABELS[key], "value": value,
            "before": before, "delta": delta,
            "good": is_good_change(key, delta) if delta else None,
            "danger": key == "stress" and value >= config.STRESS_WARNING,
        })
    return bars


def number_view(player, previous: dict | None) -> list[dict]:
    """金錢、能力值：顯示數字和跟上一頁比的變化。"""
    previous = previous or {}
    numbers = []
    for key in NUMBER_KEYS:
        value = getattr(player, key)
        delta = value - previous.get(key, value)
        numbers.append({
            "key": key, "label": config.STAT_LABELS[key], "value": value, "delta": delta,
            "good": is_good_change(key, delta) if delta else None,
        })
    return numbers


# 背景照片（v2.12）：依週數換場景，照片放在 static/bg/
BACKGROUND_WEEKS = {
    "fair": {3, 4},                  # 開學熱鬧、社團博覽會
    "library_inside": {7},           # 期中考前在圖書館裡讀書
    "dahsian": {14, 15},             # 期末考前：達賢圖書館
    "street": {9},                   # 期中考完，回到指南路的日常
    "library": {8, 16},              # 考試週：中正圖書館外觀
    "gym": {10, 11, 12},             # 系際盃那幾週
    "rain": {13},                    # 入冬的雨夜（12 月）
}
# 組員事件出現時，換成跟事件內容相符的照片
EVENT_BACKGROUNDS = {
    "member_library_seat": "dahsian",
    "member_campus_bus": "bus",
    "member_zhinan_lunch": "street",
    "member_rain_10_percent": "rain",
}
WINTER_FROM_WEEK = 13  # 第 13 週起照片轉成冬天的冷色調


def background_for(state) -> str:
    """開學（第 1～2 週）與結局用校門；組員事件用事件照片；其他週照 BACKGROUND_WEEKS，剩下的在教室。"""
    if state.phase.name in ("START", "REGISTRATION", "LOTTERY_RESULT", "ADD_DROP", "ENDING") or state.week <= 2:
        return "gate"
    if state.phase.name == "WEEK_EVENT" and state.current_event_id in EVENT_BACKGROUNDS:
        return EVENT_BACKGROUNDS[state.current_event_id]
    for name, weeks in BACKGROUND_WEEKS.items():
        if state.week in weeks:
            return name
    return "classroom"


def season_for(state) -> str:
    """第 13 週以後（12 月）是冬天，結局頁不套用。"""
    return "winter" if state.week >= WINTER_FROM_WEEK and state.phase.name != "ENDING" else ""
