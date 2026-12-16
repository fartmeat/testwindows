"""處理選課抽籤與加退選；亂數依每門課固定，重整不重抽。"""

from . import config
from .courses import calc_course_cost
from .engine import make_rng
from .models import Course, GameState, Phase


def popularity(course: Course) -> int:
    """用顯示甜度加顯示涼度計算熱門度，不使用真實屬性。"""
    return course.shown_sweet + course.shown_cool


def lottery_chance(course: Course, total_cost: int) -> float:
    """必修或未超支固定選上；其餘依熱門度調整並限制機率上下限。"""
    if course.category == "必修" or total_cost <= config.START_POINTS:
        return 1.0
    chance = (config.START_POINTS / total_cost
              - (popularity(course) - config.POPULARITY_CENTER) * config.LOTTERY_POPULARITY_WEIGHT)
    return max(config.LOTTERY_MIN_CHANCE, min(config.LOTTERY_MAX_CHANCE, chance))


def run_lottery(state: GameState, selected_ids: list[str]) -> dict[str, bool]:
    """只替勾選的課抽籤，每門課使用獨立且可重現的亂數。"""
    chosen = [course for course in state.courses if course.id in selected_ids]
    total_cost = sum(calc_course_cost(course) for course in chosen)
    return {course.id: course.category == "必修" or make_rng(state.seed, "lottery", course.id).random()
            < lottery_chance(course, total_cost) for course in chosen}


def confirm_registration(state: GameState, selected_ids: list[str], total_cost: int) -> None:
    """保存原始勾選與抽籤結果，實際課表只保留選上的課。"""
    state.selected_ids = list(selected_ids)
    state.lottery_results = run_lottery(state, selected_ids)
    state.player.course_ids = [key for key, won in state.lottery_results.items() if won]
    state.leftover_points = max(0, config.START_POINTS - total_cost)
    state.phase = Phase.LOTTERY_RESULT
    state.last_message = f"抽籤完成，剩下 {state.leftover_points} 點。"


def current_credits(state: GameState) -> int:
    """加總目前確定修讀的課程學分。"""
    return sum(c.credits for c in state.courses if c.id in state.player.course_ids)


def lottery_view(state: GameState) -> dict:
    """整理原本勾選的每門課結果，及目前學分。"""
    rows = [{"name": c.name, "credits": c.credits, "won": state.lottery_results.get(c.id, False)}
            for c in state.courses if c.id in state.selected_ids]
    return {"lottery_courses": rows, "current_credits": current_credits(state),
            "min_credits": config.MIN_CREDITS}


def add_chance(course: Course, add_bonus: float) -> float:
    """加簽依顯示熱門度與事件加成計算，不採用能力或心情。"""
    chance = (config.ADD_BASE_CHANCE
              - (popularity(course) - config.POPULARITY_CENTER) * config.ADD_POPULARITY_WEIGHT
              + add_bonus)
    return max(config.LOTTERY_MIN_CHANCE, min(config.LOTTERY_MAX_CHANCE, chance))


def choose_add_event(state: GameState, choice_index: int) -> None:
    """固定事件只能選一次；套用效果、保存加成後立即檢查危機。"""
    from .actions import describe_changes
    from .engine import check_crisis
    if state.phase != Phase.ADD_DROP or state.add_event_done:
        state.last_message = "目前不能選擇加簽事件。"
        return
    choices = config.ADD_DROP_EVENT["choices"]
    if type(choice_index) is not int or not 0 <= choice_index < len(choices):
        state.last_message = "沒有這個加簽事件選項。"
        return
    before = state.player.to_dict()
    choice = choices[choice_index]
    state.player.apply_effects(choice["effects"])
    state.add_bonus = choice["add_bonus"]
    state.add_event_done = True
    if check_crisis(state):
        return
    state.last_message = choice["label"] + "：" + describe_changes(before, state.player)


def add_errors(state: GameState, course_id: str) -> list[str]:
    """驗證申請時機、課程、一次限制與學分上限，避免偽造表單繞過。"""
    if state.phase != Phase.ADD_DROP or not state.add_event_done:
        return ["請先完成加簽事件。"]
    course = next((c for c in state.courses if c.id == course_id), None)
    if course is None or course.category == "必修":
        return ["請選擇有效的選修課程。"]
    if course_id in state.player.course_ids:
        return ["這門課已經在課表中。"]
    if course_id in state.add_attempted:
        return ["這門課已申請過加簽。"]
    if current_credits(state) + course.credits > config.MAX_CREDITS:
        return ["超過學分上限"]
    return []


def apply_add(state: GameState, course_id: str) -> None:
    """每門課只能抽一次加簽；失敗扣心情，成功則加入正式課表。"""
    from .actions import describe_changes
    from .engine import check_crisis
    errors = add_errors(state, course_id)
    if errors:
        state.last_message = "、".join(errors)
        return
    course = next(c for c in state.courses if c.id == course_id)
    state.add_attempted.append(course_id)
    won = make_rng(state.seed, "add", course_id).random() < add_chance(course, state.add_bonus)
    if won:
        state.player.course_ids.append(course_id)
        state.last_message = f"加簽成功：{course.name}。"
    else:
        before = state.player.to_dict()
        state.player.apply_effects(config.ADD_FAIL_EFFECTS)
        if check_crisis(state):
            return
        state.last_message = f"加簽失敗：{course.name}。" + describe_changes(before, state.player)


def assign_courses(state: GameState) -> list[str]:
    """不足學分時，只從原始勾選課中依真實冷甜和由低到高遞補。"""
    candidates = [c for c in state.courses
                  if c.id in state.selected_ids and c.id not in state.player.course_ids]
    # sorted 遇到同分會維持原本課表順序，不使用勾選順序打破平手。
    candidates.sort(key=lambda c: c.true_sweet + c.true_cool)
    names = []
    for course in candidates:
        if current_credits(state) >= config.MIN_CREDITS:
            break
        state.player.course_ids.append(course.id)
        state.assigned_ids.append(course.id)
        names.append(course.name)
    return names


def finish_add_drop(state: GameState) -> None:
    """事件做完才能結束；遞補不足時照樣前進，不讓玩家卡在選課頁。"""
    if state.phase != Phase.ADD_DROP or not state.add_event_done:
        state.last_message = "請先完成加簽事件。"
        return
    names = assign_courses(state)
    state.last_message = ("候補名單遞補成功：你被分到了" + "、".join(names) + "。"
                          if names else "加退選結束，進入週末。")
    state.turn = 1
    state.phase = Phase.WEEK_ACTION


def add_drop_view(state: GameState) -> dict:
    """只顯示未修選修的評價、成功率及無法申請原因，不洩漏真實值。"""
    rows = [{"id": c.id, "name": c.name, "credits": c.credits,
             "chance": add_chance(c, state.add_bonus), "errors": add_errors(state, c.id)}
            for c in state.courses if c.category != "必修" and c.id not in state.player.course_ids]
    return {"add_event": config.ADD_DROP_EVENT, "add_courses": rows,
            "current_credits": current_credits(state),
            "min_credits": config.MIN_CREDITS, "max_credits": config.MAX_CREDITS}
