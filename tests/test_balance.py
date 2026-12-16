"""驗證平衡腳本的玩法、金錢退路與真實引擎模擬。"""

import importlib

import pytest

from game.models import GameState, Phase, Player


@pytest.mark.parametrize("strategy,turn,stamina,stress,money,expected", [
    ("硬卷", 0, 80, 20, 3000, "attend"),
    ("翹課讀書", 0, 80, 20, 3000, "skip"),
    ("打工仔", 0, 80, 20, 3000, "parttime"),
    ("硬卷", 1, 80, 20, 3000, "study"),
    ("聰明卷", 1, 44, 20, 3000, "sleep"),
    ("聰明卷", 1, 45, 65, 3000, "study"),
    ("聰明卷", 1, 80, 66, 3000, "sleep"),
    ("平衡", 1, 44, 20, 3000, "sleep"),
    ("平衡", 1, 45, 20, 3000, "play"),
    ("平衡", 1, 80, 20, 299, "sleep"),
    ("翹課讀書", 1, 80, 20, 3000, "study"),
    ("打工仔", 1, 39, 20, 3000, "sleep"),
    ("打工仔", 1, 40, 20, 3000, "work"),
    ("擺爛", 1, 80, 20, 300, "play"),
    ("擺爛", 1, 80, 20, 299, "sleep"),
])
def test_strategy_boundaries_and_money_fallback(strategy, turn, stamina, stress, money, expected):
    balance = importlib.import_module("scripts.balance_check")
    state = GameState(phase=Phase.WEEK_ACTION, turn=turn,
                      player=Player(stamina=stamina, stress=stress, money=money))
    assert balance.choose_action(state, strategy) == expected


def test_balance_uses_engine_and_excludes_crisis_gpa():
    balance = importlib.import_module("scripts.balance_check")
    state = balance.simulate(0, "硬卷")
    assert state.phase == Phase.ENDING and state.week < 16 and state.crisis_reason
    assert set(state.lottery_results) == set(state.selected_ids)
    assert set(state.player.course_ids) >= {"calc", "eng1"}
    result = balance.run_strategy("硬卷", range(3))
    assert sum(result["counts"].values()) == 3
    assert result["counts"]["hospital"] + result["counts"]["burnout"] == 3
    assert result["average_gpa"] is None and result["graded_games"] == 0

@pytest.mark.parametrize("money,expected", [(199, 1), (200, 0)])
def test_balance_event_uses_first_available_choice(money, expected):
    balance = importlib.import_module("scripts.balance_check")
    state = GameState(phase=Phase.WEEK_EVENT, week=2,
                      current_event_id="late_night_snack", player=Player(money=money))
    assert balance.first_available_choice(state) == expected


def test_legal_course_lists_include_all_credit_valid_combinations():
    balance = importlib.import_module("scripts.balance_check")
    from game.models import Course
    courses = [Course(key, key, category, credits, 1, 1, 1, 1, 1, 1)
               for key, category, credits in [("r", "必修", 5), ("a", "選修", 7),
                                               ("b", "選修", 8), ("c", "通識", 6)]]
    result = balance.legal_course_lists(courses)
    assert {tuple(ids) for ids in result} == {
        ("r", "a"), ("r", "b"), ("r", "a", "b"), ("r", "a", "c"), ("r", "b", "c")}


def test_random_registration_has_rejections_and_assignment_metrics():
    balance = importlib.import_module("scripts.balance_check")
    first = balance.create_game(74)
    again = balance.create_game(74)
    assert first.phase == Phase.LOTTERY_RESULT
    assert first.selected_ids == again.selected_ids
    assert first.lottery_results == again.lottery_results
    result = balance.run_strategy("平衡", range(3))
    assert sum(result["counts"].values()) == 3
    assert 0 <= result["average_rejections"] <= 6
    assert 0 <= result["assigned_games"] <= 3
