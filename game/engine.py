"""只管理階段和危機；選課、行動與事件規則由對應模組負責。"""

import random
import secrets

from . import config
from .models import GameState, Phase


# 擴充點：之後在這裡加入特殊週次，例如 {8: Phase.MIDTERM, 10: Phase.DOUBLE_MAJOR}。
# 這些特殊階段尚未加入 Phase，Demo 先保留空表。
SPECIAL_WEEKS: dict[int, Phase] = {}


def make_rng(seed: int, *tags) -> random.Random:
    """同一局、同一週、同一用途得到同樣的亂數，方便測試和重整。"""
    return random.Random(f"{seed}-" + "-".join(map(str, tags)))


def check_crisis(state: GameState) -> bool:
    """有危機就記下原因並結束遊戲，回傳是否發生危機。"""
    if state.player.stamina <= config.PLAYER_LIMITS["stamina"][0]:
        state.crisis_reason = "體力歸零，被送進保健中心……（完整版會是住院結局）"
    elif state.player.stress >= config.PLAYER_LIMITS["stress"][1]:
        state.crisis_reason = "壓力達到上限，需要暫停學期好好休息……"
    else:
        return False
    state.phase = Phase.ENDING
    return True


def advance_phase(state: GameState) -> None:
    """前進一階段；呼叫前須先完成該階段的驗證與資料更新。

    選課通過才呼叫；行動或事件套用效果後也呼叫，先檢查危機。
    這裡不讀檔、不選課、不抽事件，只負責切換階段。
    """
    if state.phase == Phase.ENDING or check_crisis(state):
        return
    if state.phase == Phase.START:
        state.week = config.REGISTRATION_WEEK
        state.phase = Phase.REGISTRATION
    elif state.phase == Phase.REGISTRATION:
        state.week = config.FIRST_ACTION_WEEK
        state.phase = SPECIAL_WEEKS.get(state.week, Phase.WEEK_ACTION)
    elif state.phase == Phase.WEEK_ACTION:
        state.phase = Phase.WEEK_EVENT
    elif state.phase == Phase.WEEK_EVENT:
        state.current_event_id = None
        if state.week >= config.DEMO_LAST_WEEK:
            state.phase = Phase.ENDING
        else:
            state.week += 1
            state.phase = SPECIAL_WEEKS.get(state.week, Phase.WEEK_ACTION)


# 擴充點：期中考、成績、停修與雙輔轉流程留待完整版實作。
# 擴充點：多重結局及 ENDING_RULES 留在之後的 ending.py 實作。


def new_game(seed: int | None = None) -> GameState:
    """開新局時讀課表並產生一次評價；傳入種子可以重現同一局。"""
    from .courses import generate_reviews, load_courses
    state = GameState(seed=secrets.randbits(config.SEED_BITS) if seed is None else seed)
    state.courses = load_courses(config.COURSES_PATH)
    generate_reviews(state.courses, make_rng(state.seed, "review"))
    state.player.course_ids = [c.id for c in state.courses if c.category == "必修"]
    advance_phase(state)
    return state


def register_courses(state: GameState, selected_ids: list[str], mode: str) -> None:
    """試算只保存勾選內容；送出時通過驗證才正式進入第 2 週。"""
    from .registration import validate_registration
    if state.phase != Phase.REGISTRATION:
        state.last_message = "目前不是選課階段。"
        return
    if mode not in ("preview", "submit"):
        state.last_message = "請使用試算或確認送出課表按鈕。"
        return
    state.player.course_ids = list(selected_ids)
    result = validate_registration(selected_ids, state.courses)
    if not result.ok:
        state.last_message = "課表未通過，請依下方提示調整並重新試算。"
    elif mode == "preview":
        state.last_message = "試算完成，課表符合規則，可以確認送出。"
    else:
        state.leftover_points = config.START_POINTS - result.total_cost
        state.last_message = f"選課完成，剩下 {state.leftover_points} 點。"
        advance_phase(state)


def perform_action(state: GameState, action_id: str) -> None:
    """協調每週行動與事件抽選，路由不必知道遊戲規則。"""
    from .actions import do_action
    from .events import current_event
    do_action(state, action_id)
    if state.phase == Phase.WEEK_EVENT:
        current_event(state)


def choose_event(state: GameState, raw_index: str) -> None:
    """把表單的選項編號轉成整數，交給事件模組驗證及處理。"""
    from .events import resolve_choice
    try:
        index = int(raw_index)
    except (ValueError, TypeError):
        state.last_message = "請選擇有效的事件選項。"
        return
    resolve_choice(state, index)


def registration_view(state: GameState) -> dict:
    """提供課程表及試算結果；頁面不需要自己算點數或學分。"""
    from .courses import course_view
    from .registration import validate_registration
    result = validate_registration(state.player.course_ids, state.courses)
    return {
        "courses": [course_view(c) for c in state.courses],
        "selected_ids": state.player.course_ids,
        "registration": result,
        "start_points": config.START_POINTS,
        "min_credits": config.MIN_CREDITS,
        "max_credits": config.MAX_CREDITS,
    }


def event_view(state: GameState) -> dict:
    """提供固定的本週事件，以及各個選項未達門檻的原因。"""
    from .events import check_require, current_event
    event = current_event(state)
    choices = [{"label": choice["label"], "index": index,
                "errors": check_require(state.player, choice.get("require", {}))}
               for index, choice in enumerate(event["choices"])]
    return {"event": event, "choices": choices}


def get_view(state: GameState) -> tuple[str, dict]:
    """依階段準備模板資料，遊戲內容集中在遊戲套件裡。"""
    from .actions import action_options
    from .ending import decide_ending
    templates = {Phase.START: "start.html", Phase.REGISTRATION: "registration.html",
                 Phase.WEEK_ACTION: "week_action.html", Phase.WEEK_EVENT: "week_event.html",
                 Phase.ENDING: "ending.html"}
    context = {"state": state, "last_week": config.DEMO_LAST_WEEK,
               "stat_labels": config.STAT_LABELS, "stress_warning": config.STRESS_WARNING}
    if state.phase == Phase.REGISTRATION:
        context.update(registration_view(state))
    elif state.phase == Phase.WEEK_ACTION:
        context["actions"] = action_options(state.player)
    elif state.phase == Phase.WEEK_EVENT:
        context.update(event_view(state))
    elif state.phase == Phase.ENDING:
        context["ending"] = decide_ending(state)
    return templates[state.phase], context
