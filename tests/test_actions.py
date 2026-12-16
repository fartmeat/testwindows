"""驗證回合行動、每週結算與危機中止。"""

import pytest

from game import actions, config, engine
from game.models import Course, GameState, Phase, Player


@pytest.fixture
def no_events(monkeypatch):
    """關閉擲骰觸發，讓測試只觀察兩回合及結算。"""
    for turn in config.TURNS:
        monkeypatch.setitem(turn, "event_chance", 0)


def test_find_action_in_both_turns():
    assert actions.find_action("attend")["category"] == "study"
    assert actions.find_action("sleep")["effects"]["stamina"] == 12
    assert actions.find_action("unknown") is None


def test_two_turns_apply_course_load_only_at_week_end(no_events):
    course = Course("a", "測試課", "選修", 3, 4, 1, 8, 9, 9, 1)
    state = GameState(phase=Phase.WEEK_ACTION, week=2, courses=[course],
                      player=Player(course_ids=["a"]))
    engine.perform_action(state, "attend")
    assert (state.week, state.turn, state.phase) == (2, 1, Phase.WEEK_ACTION)
    assert (state.player.coursework, state.player.ability, state.player.stress) == (64, 0, 23)
    engine.perform_action(state, "sleep")
    assert (state.week, state.turn, state.phase) == (3, 0, Phase.WEEK_ACTION)
    assert (state.player.coursework, state.player.ability, state.player.stress) == (
        64 - config.COURSEWORK_DECAY, 1, 19)
    assert state.events_this_week == 0
    assert state.player.action_log == ["attend", "sleep"]


def test_wrong_turn_and_unaffordable_action_leave_values_unchanged(no_events):
    state = GameState(phase=Phase.WEEK_ACTION, week=2, player=Player(money=299))
    before = state.player.to_dict()
    engine.perform_action(state, "sleep")
    assert state.player.to_dict() == before and state.turn == 0
    engine.perform_action(state, "attend")
    before = state.player.to_dict()
    engine.perform_action(state, "attend")
    assert state.player.to_dict() == before and state.turn == 1
    engine.perform_action(state, "play")
    assert state.player.to_dict() == before and state.turn == 1
    assert "金錢不足 300" in state.last_message


def test_action_crisis_stops_before_log_event_or_weekly_load(no_events):
    state = GameState(phase=Phase.WEEK_ACTION, week=2, player=Player(stamina=6))
    engine.perform_action(state, "attend")
    assert (state.phase, state.week, state.turn) == (Phase.ENDING, 2, 0)
    assert state.player.coursework == 64 and state.player.ability == 0
    assert state.player.action_log == [] and state.events_this_week == 0


def test_weekly_load_crisis_stops_before_exam(no_events):
    course = Course("a", "重課", "選修", 3, 4, 1, 8, 1, 1, 1)
    state = GameState(phase=Phase.WEEK_ACTION, week=7, turn=1, courses=[course],
                      player=Player(stress=96, course_ids=["a"]))
    engine.perform_action(state, "work")
    assert (state.phase, state.week, state.player.stress) == (Phase.ENDING, 7, 100)
    assert state.midterm_scores == {}


def test_turn_fields_round_trip_and_old_save_defaults():
    state = GameState(phase=Phase.WEEK_EVENT, week=3, turn=1, events_this_week=1)
    assert GameState.from_dict(state.to_dict()) == state
    saved = state.to_dict()
    saved.pop("turn")
    saved.pop("events_this_week")
    restored = GameState.from_dict(saved)
    assert (restored.turn, restored.events_this_week) == (0, 0)

def test_living_cost_is_paid_when_money_is_enough():
    from game.actions import weekly_living_cost
    from game.models import Player
    player = Player(money=500)
    assert weekly_living_cost(player) is False
    assert player.money == 500 - config.LIVING_COST


def test_broke_player_pays_what_is_left_and_eats_instant_noodles():
    from game.actions import weekly_living_cost
    from game.models import Player
    player = Player(money=50, stamina=50, mood=50)
    assert weekly_living_cost(player) is True
    assert player.money == 0
    assert player.stamina == 50 + config.BROKE_EFFECTS["stamina"]
    assert player.mood == 50 + config.BROKE_EFFECTS["mood"]
