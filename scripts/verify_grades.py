"""固定 seed，平日上課、週末睡覺，輸出可重現的每科成績與 GPA。

在 full/ 執行：python scripts/verify_grades.py。
"""

from pathlib import Path
import sys

# 讓直接執行 scripts 裡的腳本也能匯入同層的 game 套件。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from game import ending, engine, events, grades
from game.models import GameState, Phase


SEED = 123
COURSE_IDS = ["calc", "eng1", "prog", "econ", "astro"]


def create_game() -> GameState:
    """第 1 週以固定種子開局，送出固定且符合規則的課表。"""
    state = engine.new_game(SEED)
    engine.register_courses(state, COURSE_IDS, "submit")
    if state.phase != Phase.LOTTERY_RESULT:
        raise RuntimeError("固定課表未通過選課驗證：" + state.last_message)
    return state


def play_semester(state: GameState) -> GameState:
    """平日 attend、週末 sleep；事件選最後一個達標選項，考試週按繼續。"""
    while state.phase != Phase.ENDING:
        if state.phase == Phase.LOTTERY_RESULT:
            engine.continue_after_lottery(state)
        elif state.phase == Phase.ADD_DROP:
            engine.choose_add_drop_event(state, "2")
            engine.finish_add_drop(state)
        elif state.phase == Phase.WEEK_ACTION:
            engine.perform_action(state, "attend" if state.turn == 0 else "sleep")
        elif state.phase == Phase.WEEK_EVENT:
            event = events.current_event(state)
            available = [index for index, choice in enumerate(event["choices"])
                         if not events.check_require(state.player, choice.get("require", {}))]
            if not available:
                raise RuntimeError("事件沒有可選選項：" + event["id"])
            engine.choose_event(state, str(available[-1]))
        elif state.phase in (Phase.MIDTERM, Phase.FINAL):
            engine.continue_after_exam(state)
        else:
            raise RuntimeError("無法處理的階段：" + state.phase.value)
        # 模擬每次表單操作後存入 session，再於下一次操作還原。
        state = GameState.from_dict(state.to_dict())
    return state


def print_report(state: GameState) -> None:
    """確認完整學期後輸出每科分數與依學分加權的學期 GPA。"""
    assert state.week == 16 and state.crisis_reason is None
    assert state.player.action_log == ["sleep"] + ["attend", "sleep"] * 12
    selected = set(state.player.course_ids)
    assert set(state.midterm_scores) == set(state.final_scores) == set(state.total_scores) == selected
    print(f"seed：{SEED}")
    print(f"結束階段：{state.phase.value}；週次：{state.week}")
    print("日常行動：attend × 12、sleep × 13")
    print(f"期末平時表現：{state.player.coursework}")
    print("課程 | 學分 | 期中 | 期末 | 總成績 | 等第")
    for course in state.courses:
        if course.id in selected:
            total = state.total_scores[course.id]
            grade, _ = grades.score_to_grade(total)
            print(f"{course.name} | {course.credits} | {state.midterm_scores[course.id]} | "
                  f"{state.final_scores[course.id]} | {total} | {grade}")
    print(f"學期 GPA：{grades.calc_gpa(state.total_scores, state.courses):.2f}")
    outcome = ending.decide_ending(state)
    print(f"結局 id：{outcome['id']}")
    print(f"結局名稱：{outcome['name']}")


def main() -> None:
    """執行固定流程並列印驗收報告。"""
    print_report(play_semester(create_game()))


if __name__ == "__main__":
    main()
