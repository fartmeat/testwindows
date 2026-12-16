"""Demo 只有一種結局卡，稱號由最常做的行動決定。"""

from collections.abc import Callable

from . import config
from .courses import course_view
from .models import GameState


# 字典順序就是平手時的優先順序。
TITLES = {"study": "圖書館地縛靈", "work": "校園打工仔",
          "social": "系上社交蝴蝶", "rest": "宿舍躺平大師"}


def demo_ending(state: GameState) -> dict:
    """組成結局卡，只提供課程評價，不揭露真實屬性。"""
    log = state.player.action_log
    title = TITLES[max(TITLES, key=log.count)] if log else "開學即退場"
    return {
        "title": title,
        "stats": {label: getattr(state.player, key) for key, label in config.STAT_LABELS.items()},
        "courses": [course_view(c) for c in state.courses if c.id in state.player.course_ids],
        "crisis_reason": state.crisis_reason,
        "footer": "Demo 版到此結束。完整版將有期中考、雙輔轉與第 16 週真相揭曉！",
    }


# 擴充點：結局規則依序檢查，第一個符合的就是結局。
# 多重結局與結局圖鑑留待完整版；目前只有這一條規則。
ENDING_RULES: list[Callable[[GameState], dict | None]] = [demo_ending]


def decide_ending(state: GameState) -> dict:
    """逐一詢問規則，找到第一個符合的結局卡。"""
    for rule in ENDING_RULES:
        result = rule(state)
        if result is not None:
            return result
    return demo_ending(state)
