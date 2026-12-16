"""套用每週行動與課業負擔，留下玩家看得懂的結果文字。"""

from . import config
from .engine import advance_phase, check_crisis
from .models import Course, GameState, Phase, Player


def weekly_course_load(player: Player, courses: list[Course]) -> None:
    """課業負擔使用真實屬性計算，畫面仍然只顯示評價值。"""
    chosen = [course for course in courses if course.id in player.course_ids]
    stress = round(sum(config.COURSE_STRESS_BASE - c.true_cool for c in chosen)
                   * config.COURSE_STRESS_WEIGHT)
    ability = round(sum(c.true_solid * c.credits for c in chosen)
                    / config.COURSE_ABILITY_DIVISOR)
    player.apply_effects({"stress": stress, "ability": ability})


def describe_changes(before: dict, player: Player) -> str:
    """列出限制範圍後實際發生的變化，例如體力剩 5 就只扣 5。"""
    changes = []
    for name, label in config.STAT_LABELS.items():
        difference = getattr(player, name) - before[name]
        if difference:
            changes.append(f"{label} {difference:+d}")
    return "、".join(changes) or "數值沒有變化"


def action_errors(player: Player, action_id: str) -> list[str]:
    """依行動的金錢支出判斷能否執行，新增行動不必再寫一次規則。"""
    if action_id not in config.ACTIONS:
        return ["沒有這個行動，請重新選擇。"]
    cost = max(0, -config.ACTIONS[action_id]["effects"].get("money", 0))
    return [f"金錢不足 {cost}"] if player.money < cost else []


def action_options(player: Player) -> list[dict]:
    """提供行動按鈕的名稱與不能選的原因。"""
    return [{"id": key, "label": value["label"],
             "errors": action_errors(player, key)}
            for key, value in config.ACTIONS.items()]


def do_action(state: GameState, action_id: str) -> None:
    """執行一次行動；每次套用數值後檢查危機，再前往事件階段。"""
    if state.phase != Phase.WEEK_ACTION:
        state.last_message = "目前不是選擇每週行動的階段。"
        return
    errors = action_errors(state.player, action_id)
    if errors:
        state.last_message = "、".join(errors)
        return
    before = state.player.to_dict()
    action = config.ACTIONS[action_id]
    state.player.apply_effects(action["effects"])
    check_crisis(state)
    weekly_course_load(state.player, state.courses)
    check_crisis(state)
    state.player.action_log.append(action_id)
    state.last_message = f"你選擇{action['label']}（含本週課業負擔）：" + describe_changes(before, state.player)
    advance_phase(state)
