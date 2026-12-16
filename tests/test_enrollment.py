"""驗證抽籤公式、種子重現與結果頁。"""

import importlib

import pytest

from app import app
from game import engine
from game.models import Course, GameState, Phase, Player


def course(course_id="a", category="選修", sweet=9, cool=8, credits=3):
    """建立評價與真實屬性不同的課程，避免公式使用錯誤欄位。"""
    return Course(course_id, course_id, category, credits, 1, 1, 1, sweet, cool, 5)


@pytest.mark.parametrize("sweet,cool,cost,expected", [
    (9, 8, 125, 0.52), (3, 4, 125, 0.92),
    (9, 9, 100, 1.0), (9, 9, 10000, 0.15), (1, 1, 101, 0.95),
])
def test_lottery_probability_formula_and_limits(sweet, cool, cost, expected):
    enrollment = importlib.import_module("game.enrollment")
    chosen = course(sweet=sweet, cool=cool)
    assert enrollment.popularity(chosen) == sweet + cool
    assert enrollment.lottery_chance(chosen, cost) == pytest.approx(expected)


def test_required_and_under_budget_courses_always_win():
    enrollment = importlib.import_module("game.enrollment")
    assert enrollment.lottery_chance(course(category="必修"), 10000) == 1.0
    state = GameState(courses=[course("required", "必修"), course("a", sweet=1, cool=1)])
    assert enrollment.run_lottery(state, ["required", "a"]) == {"required": True, "a": True}


def test_lottery_is_per_course_repeatable_and_ignores_unselected():
    enrollment = importlib.import_module("game.enrollment")
    courses = [course("required", "必修"), course("a"), course("b"), course("c")]
    state = GameState(seed=74, courses=courses)
    selected = ["required", "a", "b", "c"]
    results = enrollment.run_lottery(state, selected)
    assert results["required"] is True
    assert results == {c.id: (engine.make_rng(74, "lottery", c.id).random()
                             < enrollment.lottery_chance(c, 144)) for c in courses}
    state.courses.reverse()
    assert enrollment.run_lottery(state, selected) == results
    assert set(enrollment.run_lottery(state, ["required", "a"])) == {"required", "a"}


def test_over_budget_submission_shows_warning_chance_and_lottery_result():
    client = app.test_client()
    state = engine.new_game(74)
    with client.session_transaction() as saved:
        saved["state"] = state.to_dict()
    ids = ["calc", "eng1", "psych", "film", "board"]
    client.post("/register", data={"course_ids": ids, "mode": "preview"})
    page = client.get("/").get_data(as_text=True)
    assert "預估中籤率" in page and "選修課可能落選" in page
    assert "熱門課（評價越甜、越涼）越難選上。" in page
    client.post("/register", data={"course_ids": ids, "mode": "submit"})
    with client.session_transaction() as saved:
        result = GameState.from_dict(saved["state"])
    assert result.phase.value == "LOTTERY_RESULT" and result.week == 1
    assert result.selected_ids == ids and result.leftover_points == 0
    assert set(result.player.course_ids) == {key for key, won in result.lottery_results.items() if won}
    page = client.get("/").get_data(as_text=True)
    assert "第 1 週｜選課結果公布" in page and "進入第 2 週" in page
    assert "✔ 選上" in page and "✘ 落選" in page
    before = result.to_dict()
    client.get("/")
    with client.session_transaction() as saved:
        assert saved["state"] == before
    assert client.post("/lottery/continue").status_code == 302

def add_state():
    """四門候選課的真實冷甜和為 2、4、4、18，顯示值則不同。"""
    courses = [course("r", "必修", credits=5), course("low", credits=3),
               course("tie_first", credits=2), course("tie_last", credits=2),
               course("high", credits=3)]
    courses[2].true_sweet = courses[3].true_sweet = 2
    courses[2].true_cool = courses[3].true_cool = 2
    courses[4].true_sweet = courses[4].true_cool = 9
    return GameState(phase=Phase.ADD_DROP, week=2, courses=courses,
                     player=Player(course_ids=["r"]),
                     selected_ids=["r", "high", "tie_last", "low", "tie_first"],
                     lottery_results={c.id: c.id == "r" for c in courses},
                     add_event_done=True)


@pytest.mark.parametrize("bonus,expected", [(0.0, 0.39), (0.1, 0.49), (0.2, 0.59)])
def test_add_probability_includes_bonus(bonus, expected):
    from game import enrollment
    assert enrollment.add_chance(course(), bonus) == pytest.approx(expected)


def test_add_event_runs_once_and_crisis_stops_later_flow():
    from game import enrollment
    state = add_state()
    state.add_event_done = False
    state.player.stamina = 8
    enrollment.choose_add_event(state, 0)
    assert state.add_event_done and state.add_bonus == 0.2
    assert state.phase == Phase.ENDING and state.player.stamina == 0
    enrollment.choose_add_event(state, 1)
    assert state.add_bonus == 0.2 and state.player.mood == 60


def test_each_course_only_one_attempt_even_after_failed_application(monkeypatch):
    from game import enrollment
    monkeypatch.setattr(enrollment, "add_chance", lambda c, bonus: 0.0)
    state = add_state()
    enrollment.apply_add(state, "low")
    assert state.add_attempted == ["low"] and state.player.mood == 55
    assert state.player.course_ids == ["r"]
    enrollment.apply_add(state, "low")
    assert state.add_attempted == ["low"] and state.player.mood == 55


def test_add_success_and_credit_limit_are_enforced(monkeypatch):
    from game import enrollment
    monkeypatch.setattr(enrollment, "add_chance", lambda c, bonus: 1.0)
    state = add_state()
    enrollment.apply_add(state, "low")
    assert state.player.course_ids == ["r", "low"]
    assert state.add_attempted == ["low"]
    enrollment.apply_add(state, "low")
    assert state.player.course_ids == ["r", "low"]
    state.courses[0].credits = 18
    enrollment.apply_add(state, "high")
    assert "high" not in state.add_attempted and "high" not in state.player.course_ids
    assert "超過學分上限" in state.last_message


def test_assignment_uses_lowest_true_sum_then_catalog_order():
    from game import enrollment
    state = add_state()
    state.add_attempted = ["low", "tie_first", "tie_last"]
    enrollment.finish_add_drop(state)
    assert enrollment.current_credits(state) == 12
    assert state.assigned_ids == ["low", "tie_first", "tie_last"]
    assert "high" not in state.player.course_ids
    assert (state.phase, state.turn, state.week) == (Phase.WEEK_ACTION, 1, 2)
    assert "候補名單遞補成功：你被分到了" in state.last_message


def test_assignment_never_adds_unselected_and_empty_pool_does_not_block():
    from game import enrollment
    state = add_state()
    state.selected_ids = ["r"]
    enrollment.finish_add_drop(state)
    assert state.player.course_ids == ["r"] and state.assigned_ids == []
    assert (state.phase, state.turn) == (Phase.WEEK_ACTION, 1)


def test_enrollment_lists_and_results_are_independent_after_restore():
    state = add_state()
    state.lottery_results = {"r": True, "low": False}
    state.add_attempted = ["high"]
    state.assigned_ids = ["low"]
    restored = GameState.from_dict(state.to_dict())
    assert restored == state
    saved = state.to_dict()
    restored = GameState.from_dict(saved)
    saved["selected_ids"].clear()
    saved["add_attempted"].clear()
    saved["assigned_ids"].clear()
    saved["lottery_results"]["r"] = False
    assert restored.selected_ids and restored.add_attempted and restored.assigned_ids
    assert restored.lottery_results["r"] is True
    for name in ("selected_ids", "lottery_results", "add_bonus", "add_event_done",
                 "add_attempted", "assigned_ids"):
        saved.pop(name)
    old = GameState.from_dict(saved)
    assert old.selected_ids == old.add_attempted == old.assigned_ids == []
    assert old.add_bonus == 0 and old.add_event_done is False and old.lottery_results == {}


def test_week_two_add_drop_routes_skip_weekday_action_and_event(monkeypatch):
    from game import config
    for turn in config.TURNS:
        monkeypatch.setitem(turn, "event_chance", 1)
    client = app.test_client()
    state = engine.new_game(74)
    ids = ["calc", "eng1", "psych", "film", "board"]
    engine.register_courses(state, ids, "submit")
    with client.session_transaction() as saved:
        saved["state"] = state.to_dict()
    client.post("/lottery/continue")
    page = client.get("/").get_data(as_text=True)
    assert "第 2 週｜加退選" in page and "加退選週開始了" in page
    assert "申請加簽" not in page
    client.post("/action", data={"action_id": "attend"})
    client.post("/add-drop/finish")
    with client.session_transaction() as saved:
        state = GameState.from_dict(saved["state"])
    assert state.phase == Phase.ADD_DROP and state.player.action_log == []
    client.post("/add-drop/event", data={"choice_index": "0"})
    page = client.get("/").get_data(as_text=True)
    assert "申請加簽" in page and "成功率" in page and "結束加退選" in page
    client.post("/add-drop/apply", data={"course_id": "missing"})
    client.post("/add-drop/finish")
    with client.session_transaction() as saved:
        state = GameState.from_dict(saved["state"])
    assert (state.phase, state.week, state.turn) == (Phase.WEEK_ACTION, 2, 1)
    assert state.events_this_week == 0 and state.player.action_log == []
    client.post("/action", data={"action_id": "sleep"})
    client.post("/event", data={"choice_index": "0"})
    with client.session_transaction() as saved:
        state = GameState.from_dict(saved["state"])
    assert (state.phase, state.week, state.turn) == (Phase.WEEK_ACTION, 3, 0)


def test_assigned_courses_are_marked_only_in_ending_truth_table():
    from game import enrollment
    state = add_state()
    enrollment.finish_add_drop(state)
    state.phase = Phase.ENDING
    client = app.test_client()
    with client.session_transaction() as saved:
        saved["state"] = state.to_dict()
    page = client.get("/").get_data(as_text=True)
    assert page.count("（遞補）") == 3
    assert 'class="muted">（遞補）' in page


@pytest.mark.parametrize("seed", [74, 137, 252, 323])
def test_previously_stuck_seeds_reach_week_sixteen(seed):
    from scripts import balance_check, verify_grades
    from game import registration
    state = balance_check.create_game(seed)
    assert state.phase == Phase.LOTTERY_RESULT
    assert registration.validate_registration(state.selected_ids, state.courses).ok
    result = verify_grades.play_semester(state)
    assert result.phase == Phase.ENDING and result.week == 16
    assert set(result.total_scores) == set(result.player.course_ids)


def test_under_budget_preview_hides_estimated_chance_column():
    client = app.test_client()
    state = engine.new_game(123)
    with client.session_transaction() as saved:
        saved["state"] = state.to_dict()
    client.post("/register", data={"course_ids": ["calc", "eng1", "prog", "econ", "astro"],
                                  "mode": "preview"})
    page = client.get("/").get_data(as_text=True)
    assert "預估中籤率" not in page and "選修課可能落選" not in page


@pytest.mark.parametrize("bonus,expected", [(-100, 0.15), (100, 0.95)])
def test_add_probability_is_clamped(bonus, expected):
    from game import enrollment
    assert enrollment.add_chance(course(), bonus) == expected


def test_add_rng_is_fixed_per_course_and_survives_session_restore():
    from game import enrollment
    state = add_state()
    state.seed, state.add_bonus = 74, 0.1
    expected = engine.make_rng(74, "add", "low").random() < enrollment.add_chance(state.courses[1], 0.1)
    enrollment.apply_add(state, "low")
    assert ("low" in state.player.course_ids) == expected
    state = GameState.from_dict(state.to_dict())
    before = state.player.to_dict()
    enrollment.apply_add(state, "low")
    assert state.player.to_dict() == before and state.add_attempted == ["low"]


@pytest.mark.parametrize("course_id", ["r", "unknown"])
def test_invalid_add_does_not_consume_attempt_or_change_player(course_id):
    from game import enrollment
    state = add_state()
    before = state.player.to_dict()
    enrollment.apply_add(state, course_id)
    assert state.player.to_dict() == before and state.add_attempted == []


def test_add_drop_page_includes_never_selected_courses_and_disables_over_limit():
    state = add_state()
    state.courses[0].credits = 19
    state.selected_ids = ["r", "low"]
    client = app.test_client()
    with client.session_transaction() as saved:
        saved["state"] = state.to_dict()
    page = client.get("/").get_data(as_text=True)
    assert 'value="high"' in page and 'disabled title="超過學分上限"' in page
    before = state.player.to_dict()
    client.post("/add-drop/apply", data={"course_id": "high"})
    with client.session_transaction() as saved:
        state = GameState.from_dict(saved["state"])
    assert state.player.to_dict() == before and state.add_attempted == []


def test_finish_and_special_event_cannot_be_replayed_after_weekend():
    from game import enrollment
    state = add_state()
    enrollment.finish_add_drop(state)
    before = state.player.to_dict()
    enrollment.choose_add_event(state, 0)
    enrollment.apply_add(state, "high")
    enrollment.finish_add_drop(state)
    assert state.player.to_dict() == before
    assert (state.phase, state.week, state.turn) == (Phase.WEEK_ACTION, 2, 1)
