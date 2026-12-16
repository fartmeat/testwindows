"""套用每週行動與課業負擔，留下玩家看得懂的結果文字。"""

from . import config
from .engine import after_turn, check_crisis
from .models import Course, GameState, Phase, Player


def weekly_course_load(player: Player, courses: list[Course]) -> None:
    """只在每個日常週結束時套用一次課業負擔與平時表現下降。"""
    chosen = [course for course in courses if course.id in player.course_ids]
    stress = round(sum(config.COURSE_STRESS_BASE - c.true_cool for c in chosen)
                   * config.COURSE_STRESS_WEIGHT)
    ability = round(sum(c.true_solid * c.credits for c in chosen)
                    / config.COURSE_ABILITY_DIVISOR)
    player.apply_effects({"stress": stress, "ability": ability,
                          "coursework": -config.COURSEWORK_DECAY})


def weekly_living_cost(player: Player) -> bool:
    """每週扣生活費；錢不夠就付掉剩下的錢並套用 BROKE_EFFECTS，回傳是否沒錢。"""
    if player.money >= config.LIVING_COST:
        player.apply_effects({"money": -config.LIVING_COST})
        return False
    player.apply_effects({"money": -player.money, **config.BROKE_EFFECTS})
    return True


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
    action = find_action(action_id)
    if action is None:
        return ["沒有這個行動，請重新選擇。"]
    cost = max(0, -action["effects"].get("money", 0))
    return [f"金錢不足 {cost}"] if player.money < cost else []


def current_turn(state: GameState) -> dict:
    """依本週的回合索引，取得回合名稱、行動和事件機率。"""
    return config.TURNS[state.turn]


def find_action(action_id: str) -> dict | None:
    """在全部回合尋找行動；找不到就回傳 None。"""
    for turn in config.TURNS:
        if action_id in turn["actions"]:
            return turn["actions"][action_id]
    return None


def action_options(state: GameState) -> list[dict]:
    """只提供目前回合的行動按鈕與不能選的原因。"""
    return [{"id": key, "label": value["label"],
             "errors": action_errors(state.player, key)}
            for key, value in current_turn(state)["actions"].items()]


def do_action(state: GameState, action_id: str) -> None:
    """驗證目前回合的行動，套用效果後檢查危機，再擲事件骰。"""
    if state.phase != Phase.WEEK_ACTION:
        state.last_message = "目前不是選擇每週行動的階段。"
        return
    if action_id not in current_turn(state)["actions"]:
        state.last_message = "目前回合不能選擇這個行動。"
        return
    errors = action_errors(state.player, action_id)
    if errors:
        state.last_message = "、".join(errors)
        return
    before = state.player.to_dict()
    action = current_turn(state)["actions"][action_id]
    state.player.apply_effects(action["effects"])
    if check_crisis(state):
        return
    state.last_message = f"你選擇{action['label']}：" + describe_changes(before, state.player)
    state.player.action_log.append(action_id)
    after_turn(state)
