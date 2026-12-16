"""使用真實引擎，為六種玩法各跑 100 個 seed，不自動調整數值。

在 full/ 執行：python scripts/balance_check.py。
"""

from collections import Counter
from collections.abc import Iterable
from itertools import combinations
from pathlib import Path
import random
from statistics import mean
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from game import actions, config, ending, engine, events
from game.models import Course, GameState, Phase, Player


STRATEGIES = ("硬卷", "聰明卷", "平衡", "翹課讀書", "打工仔", "擺爛")


def weekend_action(player: Player, strategy: str) -> str:
    """依規格的體力、壓力門檻選週末行動，金錢由呼叫端檢查。"""
    if strategy in ("硬卷", "翹課讀書"):
        return "study"
    if strategy == "聰明卷":
        return "sleep" if player.stamina < 45 or player.stress > 65 else "study"
    if strategy == "平衡":
        return "sleep" if player.stamina < 45 else "play"
    if strategy == "打工仔":
        return "sleep" if player.stamina < 40 else "work"
    return "play"


def choose_action(state: GameState, strategy: str) -> str:
    """依玩法選目前回合的行動；錢不夠時用該回合最後一個行動。"""
    turn = actions.current_turn(state)
    if turn["id"] == "weekday":
        action_id = {"翹課讀書": "skip", "擺爛": "skip", "打工仔": "parttime"}.get(strategy, "attend")
    else:
        action_id = weekend_action(state.player, strategy)
    if actions.action_errors(state.player, action_id):
        return list(turn["actions"])[-1]
    return action_id


def legal_course_lists(courses: list[Course]) -> list[list[str]]:
    """枚舉必修加各種選修組合，只保留學分合法的課表，不限制點數。"""
    required = [c for c in courses if c.category == "必修"]
    electives = [c for c in courses if c.category != "必修"]
    result = []
    for count in range(len(electives) + 1):
        for extra in combinations(electives, count):
            chosen = required + list(extra)
            credits = sum(c.credits for c in chosen)
            if config.MIN_CREDITS <= credits <= config.MAX_CREDITS:
                result.append([c.id for c in chosen])
    return result


def create_game(seed: int) -> GameState:
    """隨機挑一張學分合法課表，正式送出選課並停在抽籤結果頁。"""
    state = engine.new_game(seed)
    candidates = legal_course_lists(state.courses)
    if not candidates:
        raise RuntimeError("課程資料沒有學分合法的課表。")
    engine.register_courses(state, random.Random(seed).choice(candidates), "submit")
    if state.phase != Phase.LOTTERY_RESULT:
        raise RuntimeError("課表無法送出：" + state.last_message)
    return state


def first_available_choice(state: GameState) -> int:
    """事件固定選第一個達標選項，沒有可選選項時直接報錯。"""
    event = events.current_event(state)
    for index, choice in enumerate(event["choices"]):
        if not events.check_require(state.player, choice.get("require", {})):
            return index
    raise RuntimeError("事件沒有可選選項：" + event["id"])


def simulate(seed: int, strategy: str) -> GameState:
    """從正式選課抽籤跑到結局；引擎停滯時報錯，避免無限執行。"""
    state = create_game(seed)
    for _ in range(100):
        if state.phase == Phase.ENDING:
            return state
        if state.phase == Phase.LOTTERY_RESULT:
            engine.continue_after_lottery(state)
        elif state.phase == Phase.ADD_DROP:
            complete_add_drop(state)
        elif state.phase == Phase.WEEK_ACTION:
            engine.perform_action(state, choose_action(state, strategy))
        elif state.phase == Phase.WEEK_EVENT:
            engine.choose_event(state, str(first_available_choice(state)))
        elif state.phase in (Phase.MIDTERM, Phase.FINAL):
            engine.continue_after_exam(state)
        else:
            raise RuntimeError("無法處理的階段：" + state.phase.value)
    raise RuntimeError(f"玩法 {strategy}、seed {seed} 超過 100 次操作仍未結束。")


def run_strategy(strategy: str, seeds: Iterable[int]) -> dict:
    """統計結局；平均 GPA 只納入有成績單的完整學期。"""
    counts = Counter({key: 0 for key in config.ENDINGS})
    gpas = []
    rejections, assigned_games = [], 0
    for seed in seeds:
        state = simulate(seed, strategy)
        outcome = ending.decide_ending(state)
        counts[outcome["id"]] += 1
        rejections.append(sum(not won for won in state.lottery_results.values()))
        assigned_games += bool(state.assigned_ids)
        if outcome["gpa"] is not None:
            gpas.append(outcome["gpa"])
    return {"counts": counts, "average_gpa": mean(gpas) if gpas else None,
            "graded_games": len(gpas), "average_rejections": mean(rejections) if rejections else 0,
            "assigned_games": assigned_games}


def main() -> None:
    """列印固定 seed 範圍、模擬假設、六種玩法的結局與平均 GPA。"""
    print("每種玩法 seed 0～99，共 100 局；事件選第一個可選選項。")
    print("每局隨機挑學分合法課表，正式送出選課抽籤。")
    print("加簽事件選第一個，全部落選課申請一次加簽，再結束加退選。")
    print("平均 GPA 只計完整學期；危機結局不計入，無樣本顯示 —。")
    for strategy in STRATEGIES:
        result = run_strategy(strategy, range(100))
        counts = "、".join(f"{key}={value}" for key, value in result["counts"].items())
        gpa = result["average_gpa"]
        average = "—" if gpa is None else f"{gpa:.2f}"
        print(f"{strategy}：{counts}；平均 GPA={average}（有效樣本 {result['graded_games']}）；"
              f"平均落選門數={result['average_rejections']:.2f}；遞補發生局數={result['assigned_games']}")

def complete_add_drop(state: GameState) -> None:
    """事件選第一個，再對全部落選課申請加簽，最後結束加退選。"""
    engine.choose_add_drop_event(state, "0")
    for course in state.courses:
        if state.phase != Phase.ADD_DROP:
            return
        if course.id in state.selected_ids and not state.lottery_results.get(course.id, True):
            engine.apply_add_course(state, course.id)
    engine.finish_add_drop(state)


if __name__ == "__main__":
    main()
