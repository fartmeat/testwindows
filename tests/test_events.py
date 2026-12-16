"""驗證事件資料、備用事件與選項處理。"""

import json

import pytest

from game import config, events
from game.engine import make_rng
from game.models import GameState, Phase, Player


@pytest.mark.parametrize("content", ["{", "{}", "null", "[null, 1]"])
def test_broken_json_uses_fallback(tmp_path, content):
    path = tmp_path / "events.json"
    path.write_text(content, encoding="utf-8")
    loaded = events.load_events(path)
    assert events.pick_event(loaded, 2, make_rng(1, "event", 2)) == events.FALLBACK_EVENT


def test_missing_json_and_no_matching_week_use_fallback(tmp_path):
    loaded = events.load_events(tmp_path / "missing.json")
    assert events.pick_event(loaded, 2, make_rng(1)) == events.FALLBACK_EVENT
    loaded = events.load_events(config.EVENTS_PATH)
    assert len(loaded) == 3
    assert events.pick_event(loaded, 99, make_rng(1)) == events.FALLBACK_EVENT


def test_require_checks_each_threshold():
    player = Player(money=199, mood=40)
    assert events.check_require(player, {"money": 200, "mood": 40}) == ["金錢未達 200"]
    assert events.check_require(player, {"mood": 40}) == []
    assert events.check_require(player, {}) == []


@pytest.mark.parametrize("change", [
    {"weeks": "2"}, {"weight": 0}, {"weight": float("nan")}, {"weight": 10 ** 400},
    {"choices": []}, {"choices": [{"label": "錯誤", "effects": {"money": "多"}}]},
    {"choices": [{"label": "錯誤", "effects": {}, "require": {"unknown": 1}}]},
])
def test_invalid_event_is_rejected(change):
    event = dict(events.FALLBACK_EVENT, weeks=[2])
    event.update(change)
    assert events.validate_event(event)


def test_bad_and_duplicate_records_are_skipped(tmp_path, capsys):
    good = dict(events.FALLBACK_EVENT, weeks=[2])
    path = tmp_path / "events.json"
    path.write_text(json.dumps([good, {"id": "bad"}, good]), encoding="utf-8")
    assert len(events.load_events(path)) == 1
    assert "警告" in capsys.readouterr().out


def test_unaffordable_or_invalid_choice_does_not_advance():
    state = GameState(phase=Phase.WEEK_EVENT, week=2,
                      current_event_id="late_night_snack", player=Player(money=199))
    before = state.player.to_dict()
    events.resolve_choice(state, 0)
    assert state.player.to_dict() == before
    assert state.phase == Phase.WEEK_EVENT
    assert "金錢未達" in state.last_message
    events.resolve_choice(state, -1)
    assert state.player.to_dict() == before
    assert state.phase == Phase.WEEK_EVENT


def test_event_effects_and_crisis_are_applied():
    state = GameState(phase=Phase.WEEK_EVENT, week=2,
                      current_event_id="late_night_snack", player=Player(stamina=8))
    events.resolve_choice(state, 0)
    assert (state.player.stamina, state.player.money, state.player.mood) == (0, 2800, 72)
    assert state.phase == Phase.ENDING
    assert state.crisis_reason


def test_event_is_stable_on_refresh():
    state = GameState(phase=Phase.WEEK_EVENT, seed=123, week=2)
    first = events.current_event(state)
    assert events.current_event(state) == first
    assert state.current_event_id == first["id"]
