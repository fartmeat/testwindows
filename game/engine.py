"""只管理階段和危機；選課、行動與事件規則由對應模組負責。"""

import random
import secrets

from . import config
from .models import GameState, Phase


# 擴充點：特殊週次集中設定；其他特殊流程留待之後加入。
SPECIAL_WEEKS: dict[int, Phase] = {
    config.FIRST_ACTION_WEEK: Phase.ADD_DROP,
    config.MIDTERM_WEEK: Phase.MIDTERM,
    config.FINAL_WEEK: Phase.FINAL,
}


def make_rng(seed: int, *tags) -> random.Random:
    """同一局、同一週、同一用途得到同樣的亂數，方便測試和重整。"""
    return random.Random(f"{seed}-" + "-".join(map(str, tags)))


def check_crisis(state: GameState) -> bool:
    """有危機就記下原因並結束遊戲，回傳是否發生危機。"""
    if state.player.stamina <= config.PLAYER_LIMITS["stamina"][0]:
        state.crisis_reason = config.ENDINGS["hospital"]["description"]
    elif state.player.stress >= config.PLAYER_LIMITS["stress"][1]:
        state.crisis_reason = config.ENDINGS["burnout"]["description"]
    else:
        return False
    state.phase = Phase.ENDING
    return True


def advance_phase(state: GameState) -> None:
    """開始與選課前進一階段；日常行動及事件交給回合流程。"""
    if state.phase == Phase.ENDING or check_crisis(state):
        return
    if state.phase == Phase.START:
        state.week = config.REGISTRATION_WEEK
        state.phase = Phase.REGISTRATION
    elif state.phase == Phase.REGISTRATION:
        state.phase = Phase.LOTTERY_RESULT
    elif state.phase == Phase.LOTTERY_RESULT:
        continue_after_lottery(state)
    elif state.phase == Phase.WEEK_ACTION:
        after_turn(state)
    elif state.phase == Phase.WEEK_EVENT:
        next_turn(state)


def after_turn(state: GameState) -> None:
    """本週尚有事件名額才擲骰；觸發時抽事件，否則前進回合。"""
    from .actions import current_turn
    from .events import current_event
    if state.phase != Phase.WEEK_ACTION or check_crisis(state):
        return
    if state.events_this_week < config.MAX_EVENTS_PER_WEEK:
        roll = make_rng(state.seed, "event_roll", state.week, state.turn).random()
        if roll < current_turn(state)["event_chance"]:
            state.phase = Phase.WEEK_EVENT
            state.events_this_week += 1
            current_event(state)
            return
    next_turn(state)


def next_turn(state: GameState) -> None:
    """事件或行動完成後進入下一回合，最後一回合結束才每週結算。"""
    if state.phase not in (Phase.WEEK_ACTION, Phase.WEEK_EVENT) or check_crisis(state):
        return
    state.current_event_id = None
    if state.turn + 1 < len(config.TURNS):
        state.turn += 1
        state.phase = Phase.WEEK_ACTION
    else:
        end_week(state)


def end_week(state: GameState) -> None:
    """每週只套用一次課業負擔，危機發生就停止，否則進入下一週。"""
    from .actions import describe_changes, weekly_course_load, weekly_living_cost
    if state.phase not in (Phase.WEEK_ACTION, Phase.WEEK_EVENT):
        return
    before = state.player.to_dict()
    weekly_course_load(state.player, state.courses)
    broke = weekly_living_cost(state.player)
    if check_crisis(state):
        return
    state.last_message += "；本週課業負擔與生活費：" + describe_changes(before, state.player)
    if broke:
        state.last_message += "（錢不夠付生活費，這週只能吃泡麵……）"
    if state.week >= config.LAST_WEEK:
        state.phase = Phase.ENDING
    else:
        start_week(state, state.week + 1)


def start_week(state: GameState, week: int) -> None:
    """決定新週的階段；考試壓力與成績只在進入該週時處理。"""
    state.week = week
    state.current_event_id = None
    state.turn = 0
    state.events_this_week = 0
    state.phase = SPECIAL_WEEKS.get(week, Phase.WEEK_ACTION)
    if state.phase in (Phase.MIDTERM, Phase.FINAL):
        before = state.player.stress
        state.player.apply_effects({"stress": config.EXAM_STRESS})
        if not check_crisis(state):
            record_exam_scores(state)
        change = state.player.stress - before
        state.last_message = f"第 {week} 週考試週：壓力 {change:+d}。"


def record_exam_scores(state: GameState) -> None:
    """期中保存當次分數，期末另外保存總成績；畫面重整不呼叫這裡。"""
    from .grades import calc_exam_scores, calc_total_scores
    if state.phase == Phase.MIDTERM:
        state.midterm_scores = calc_exam_scores(state)
    elif state.phase == Phase.FINAL:
        state.final_scores = calc_exam_scores(state)
        state.total_scores = calc_total_scores(state)


def continue_after_exam(state: GameState) -> None:
    """期中考後進下一週；期末考後結束。重複送出不能跳過日常週。"""
    if state.phase not in (Phase.MIDTERM, Phase.FINAL):
        state.last_message = "目前不是考試週。"
        return
    if check_crisis(state):
        return
    if state.phase == Phase.FINAL:
        state.phase = Phase.ENDING
    else:
        start_week(state, state.week + 1)


# 擴充點：停修與雙輔轉流程留待後續實作。
# 擴充點：新增結局時，在 ending.py 的 ENDING_RULES 加入規則。


def new_game(seed: int | None = None) -> GameState:
    """開新局時讀課表並產生一次評價；傳入種子可以重現同一局。"""
    from .courses import generate_reviews, load_courses
    state = GameState(seed=secrets.randbits(config.SEED_BITS) if seed is None else seed)
    state.courses = load_courses(config.COURSES_PATH)
    generate_reviews(state.courses, make_rng(state.seed, "review"))
    state.player.course_ids = [c.id for c in state.courses if c.category == "必修"]
    state.selected_ids = list(state.player.course_ids)
    advance_phase(state)
    return state


def register_courses(state: GameState, selected_ids: list[str], mode: str) -> None:
    """試算保存勾選；送出通過驗證後抽籤，超支只警告、不阻擋。"""
    from .enrollment import confirm_registration
    from .registration import validate_registration
    if state.phase != Phase.REGISTRATION:
        state.last_message = "目前不是選課階段。"
        return
    if mode not in ("preview", "submit"):
        state.last_message = "請使用試算或確認送出課表按鈕。"
        return
    state.selected_ids = list(selected_ids)
    result = validate_registration(selected_ids, state.courses)
    if not result.ok:
        state.last_message = "課表未通過，請依下方提示調整並重新試算。"
    elif mode == "preview":
        state.last_message = "試算完成，課表符合規則，可以確認送出。"
    else:
        confirm_registration(state, selected_ids, result.total_cost)


def continue_after_lottery(state: GameState) -> None:
    """只有抽籤結果頁能前往第 2 週，重複送出不會跳過其他流程。"""
    if state.phase != Phase.LOTTERY_RESULT:
        state.last_message = "目前不是選課結果階段。"
        return
    start_week(state, config.FIRST_ACTION_WEEK)
    state.last_message = "第 2 週加退選開始。"


def choose_add_drop_event(state: GameState, raw_index: str) -> None:
    """把加簽事件的表單編號轉為整數，再交給選課模組驗證。"""
    from .enrollment import choose_add_event
    try:
        index = int(raw_index)
    except (ValueError, TypeError):
        state.last_message = "請選擇有效的加簽事件選項。"
        return
    choose_add_event(state, index)


def apply_add_course(state: GameState, course_id: str) -> None:
    """將單門加簽申請交給選課模組處理。"""
    from .enrollment import apply_add
    apply_add(state, course_id)


def finish_add_drop(state: GameState) -> None:
    """結束加退選，交給選課模組遞補並前往週末。"""
    from .enrollment import finish_add_drop as finish
    finish(state)


def perform_action(state: GameState, action_id: str) -> None:
    """協調每週行動與事件抽選，路由不必知道遊戲規則。"""
    from .actions import do_action
    do_action(state, action_id)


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
    from .enrollment import lottery_chance
    from .registration import validate_registration
    result = validate_registration(state.selected_ids, state.courses)
    return {
        "courses": [{**course_view(c), "chance": lottery_chance(c, result.total_cost)
                     if c.id in state.selected_ids else None} for c in state.courses],
        "selected_ids": state.selected_ids,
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


def exam_view(state: GameState) -> dict:
    """整理已保存的考試分數及期中 GPA，不重抽分數或揭露真實屬性。"""
    from .grades import calc_gpa, score_to_grade
    scores = state.midterm_scores if state.phase == Phase.MIDTERM else state.final_scores
    rows = [{"name": course.name, "credits": course.credits, "score": scores[course.id],
             "grade": score_to_grade(scores[course.id])[0]}
            for course in state.courses
            if course.id in state.player.course_ids and course.id in scores]
    return {"exam_courses": rows, "midterm_gpa": calc_gpa(state.midterm_scores, state.courses),
            "exam_stress": config.EXAM_STRESS}



def phase_context(state: GameState) -> dict:
    """集中整理各階段的資料，讓主畫面函式保持簡短。"""
    from .actions import action_options, current_turn
    from .ending import decide_ending
    from .enrollment import add_drop_view, lottery_view
    if state.phase == Phase.REGISTRATION:
        return registration_view(state)
    if state.phase == Phase.LOTTERY_RESULT:
        return lottery_view(state)
    if state.phase == Phase.ADD_DROP:
        return add_drop_view(state)
    if state.phase == Phase.WEEK_ACTION:
        return {"actions": action_options(state), "turn": current_turn(state)}
    if state.phase == Phase.WEEK_EVENT:
        return {**event_view(state), "turn": current_turn(state)}
    if state.phase in (Phase.MIDTERM, Phase.FINAL):
        return exam_view(state)
    if state.phase == Phase.ENDING:
        return {"ending": decide_ending(state)}
    return {}


def get_view(state: GameState) -> tuple[str, dict]:
    """依階段準備模板資料，遊戲內容集中在遊戲套件裡。"""
    templates = {Phase.START: "start.html", Phase.REGISTRATION: "registration.html",
                 Phase.LOTTERY_RESULT: "lottery_result.html", Phase.ADD_DROP: "add_drop.html",
                 Phase.WEEK_ACTION: "week_action.html", Phase.WEEK_EVENT: "week_event.html",
                 Phase.MIDTERM: "midterm.html", Phase.FINAL: "final.html",
                 Phase.ENDING: "ending.html"}
    context = {"state": state, "last_week": config.LAST_WEEK,
               "midterm_week": config.MIDTERM_WEEK, "final_week": config.FINAL_WEEK,
               "stat_labels": config.STAT_LABELS, "stress_warning": config.STRESS_WARNING}
    context.update(phase_context(state))
    return templates[state.phase], context
