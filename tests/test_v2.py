"""驗證 v2 既有平時表現、16 週與考試階段的流程。"""

import pytest

from app import app
from game import actions, config, engine, events
from game.models import GameState, Phase, Player


def test_coursework_starts_at_sixty_and_is_bounded():
    player = Player()
    assert player.coursework == 60
    player.apply_effects({"coursework": 200})
    assert player.coursework == 100
    player.apply_effects({"coursework": -200})
    assert player.coursework == 0


def test_weekend_study_changes_coursework_before_weekly_decay(monkeypatch):
    from game import config
    monkeypatch.setitem(config.TURNS[1], "event_chance", 1)
    state = GameState(phase=Phase.WEEK_ACTION, week=2, turn=1)
    actions.do_action(state, "study")
    assert state.player.coursework == 66 and state.phase == Phase.WEEK_EVENT
    assert state.player.action_log == ["study"]
    assert "平時表現 +6" in state.last_message


@pytest.mark.parametrize("initial,expected", [(60, 60 - config.COURSEWORK_DECAY), (1, 0), (0, 0)])
def test_coursework_decay_including_lower_boundary(initial, expected):
    player = Player(coursework=initial)
    actions.weekly_course_load(player, [])
    assert player.coursework == expected


def test_existing_event_now_improves_coursework():
    state = GameState(phase=Phase.WEEK_EVENT, week=2, current_event_id="overtime")
    events.resolve_choice(state, 1)
    assert state.player.coursework == 65
    assert "平時表現 +5" in state.last_message


@pytest.mark.parametrize("previous,phase", [(7, "MIDTERM"), (15, "FINAL")])
def test_exam_entry_adds_stress_once_and_has_no_event(previous, phase):
    state = GameState(phase=Phase.WEEK_EVENT, week=previous, current_event_id="overtime")
    engine.start_week(state, previous + 1)
    assert (state.week, state.phase.value) == (previous + 1, phase)
    assert state.current_event_id is None
    assert (state.player.stress, state.player.coursework) == (30, 60)
    before = state.to_dict()
    engine.get_view(state)
    engine.get_view(state)
    assert state.to_dict() == before


@pytest.mark.parametrize("previous", [7, 15])
def test_exam_stress_can_trigger_crisis(previous):
    state = GameState(phase=Phase.WEEK_EVENT, week=previous, player=Player(stress=90))
    engine.start_week(state, previous + 1)
    assert (state.phase, state.week, state.player.stress) == (Phase.ENDING, previous + 1, 100)
    assert state.crisis_reason
    assert state.midterm_scores == state.final_scores == state.total_scores == {}


@pytest.mark.parametrize("phase,week,next_phase,next_week", [
    ("MIDTERM", 8, "WEEK_ACTION", 9), ("FINAL", 16, "ENDING", 16),
])
def test_continue_exam_does_not_repeat_or_skip_another_week(phase, week, next_phase, next_week):
    state = GameState(phase=Phase(phase), week=week)
    engine.continue_after_exam(state)
    assert (state.phase.value, state.week) == (next_phase, next_week)
    before = state.player.to_dict()
    engine.continue_after_exam(state)
    assert (state.phase.value, state.week) == (next_phase, next_week)
    assert state.player.to_dict() == before


@pytest.mark.parametrize("phase,week", [("MIDTERM", 8), ("FINAL", 16)])
def test_exam_week_rejects_action_and_event(phase, week):
    state = GameState(phase=Phase(phase), week=week)
    before = state.player.to_dict()
    engine.perform_action(state, "study")
    events.resolve_choice(state, 0)
    assert state.player.to_dict() == before
    assert (state.phase.value, state.week) == (phase, week)
    assert state.current_event_id is None


def test_coursework_is_a_dashboard_progress_bar():
    client = app.test_client()
    page = client.get("/").get_data(as_text=True)
    assert 'aria-label="平時表現"' in page
    assert page.count('role="progressbar"') == 4
    assert "共 16 週" in page


@pytest.mark.parametrize("week,phase,next_phase", [(8, "MIDTERM", "WEEK_ACTION"), (16, "FINAL", "ENDING")])
def test_exam_page_and_continue_route(week, phase, next_phase):
    client = app.test_client()
    state = GameState(phase=Phase(phase), week=week)
    with client.session_transaction() as saved:
        saved["state"] = state.to_dict()
    response = client.get("/")
    assert response.status_code == 200
    title = "期中考週" if week == 8 else "期末考週"
    assert f"第 {week} 週｜{title}" in response.get_data(as_text=True)
    assert 'action="/continue"' in response.get_data(as_text=True)
    assert client.post("/continue").status_code == 302
    with client.session_transaction() as saved:
        assert saved["state"]["phase"] == next_phase
        assert saved["state"]["week"] == (9 if week == 8 else 16)


def test_incompatible_saved_player_returns_to_start():
    client = app.test_client()
    state = GameState().to_dict()
    state["player"]["obsolete_field"] = 10
    with client.session_transaction() as saved:
        saved["state"] = state
    response = client.get("/")
    assert response.status_code == 200
    assert "請重新開始" in response.get_data(as_text=True)


def test_action_pages_show_only_current_turn_and_hide_turn_for_exams(monkeypatch):
    from game import config
    monkeypatch.setitem(config.TURNS[0], "event_chance", 0)
    client = app.test_client()
    state = GameState(phase=Phase.WEEK_ACTION, week=2)
    with client.session_transaction() as saved:
        saved["state"] = state.to_dict()
    page = client.get("/").get_data(as_text=True)
    assert "第 2 週｜平日" in page and "這週還有週末" in page
    assert "第 2 週・平日 / 共 16 週" in page
    assert 'value="attend"' in page and 'value="sleep"' not in page
    client.post("/action", data={"action_id": "attend"})
    page = client.get("/").get_data(as_text=True)
    assert "第 2 週｜週末" in page and "週末結束後進入下一週" in page
    assert 'value="sleep"' in page and 'value="attend"' not in page
    state.phase, state.week = Phase.MIDTERM, 8
    with client.session_transaction() as saved:
        saved["state"] = state.to_dict()
    page = client.get("/").get_data(as_text=True)
    assert "第 8 週 / 共 16 週" in page and "週・平日" not in page
