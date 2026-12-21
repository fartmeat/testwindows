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
    # 不寫死數量：events.json 裡的每個事件都要讀得到（組員合併新事件也不會壞）。
    raw = json.loads(config.EVENTS_PATH.read_text(encoding="utf-8"))
    assert len(loaded) == len(raw)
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


@pytest.mark.parametrize("chance", [0, 1])
def test_event_probability_extremes_and_weekly_limit(monkeypatch, chance):
    from game import engine
    for turn in config.TURNS:
        monkeypatch.setitem(turn, "event_chance", chance)
    state = GameState(phase=Phase.WEEK_ACTION, seed=123, week=2)
    engine.perform_action(state, "attend")
    if chance:
        assert (state.phase, state.turn, state.events_this_week) == (Phase.WEEK_EVENT, 0, 1)
        events.resolve_choice(state, 1)
    assert (state.phase, state.turn, state.week) == (Phase.WEEK_ACTION, 1, 2)
    engine.perform_action(state, "sleep")
    assert (state.phase, state.turn, state.week) == (Phase.WEEK_ACTION, 0, 3)
    assert "平靜的一週" not in state.last_message


def test_weekend_event_finishes_week_only_after_choice(monkeypatch, tmp_path):
    from game import engine
    monkeypatch.setitem(config.TURNS[0], "event_chance", 0)
    monkeypatch.setitem(config.TURNS[1], "event_chance", 1)
    monkeypatch.setattr(config, "EVENTS_PATH", tmp_path / "missing.json")
    state = GameState(phase=Phase.WEEK_ACTION, week=2)
    engine.perform_action(state, "attend")
    engine.perform_action(state, "sleep")
    assert (state.week, state.turn, state.events_this_week) == (2, 1, 1)
    assert state.player.coursework == 64
    assert events.current_event(state)["id"] == "fallback_quiet_week"
    events.resolve_choice(state, 0)
    assert (state.week, state.turn, state.events_this_week) == (3, 0, 0)
    assert state.player.coursework == 64 - config.COURSEWORK_DECAY


def test_event_roll_and_selection_use_week_and_turn(monkeypatch):
    from game import engine
    state = GameState(phase=Phase.WEEK_ACTION, seed=17, week=3, turn=1)
    engine.perform_action(state, "sleep")
    roll = make_rng(17, "event_roll", 3, 1).random()
    assert (state.phase == Phase.WEEK_EVENT) == (roll < 0.5)
    event_state = GameState(phase=Phase.WEEK_EVENT, seed=17, week=3, turn=1)
    expected = events.pick_event(events.load_events(config.EVENTS_PATH), 3,
                                 make_rng(17, "event", 3, 1))
    assert events.current_event(event_state) == expected


def outcome_event(**choice_extra):
    """測試用：一個選項帶兩個機率結果的事件。"""
    choice = {"label": "賭一把", "outcomes": [
        {"chance": 60, "title": "成功", "text": "好耶", "effects": {"mood": 10}},
        {"chance": 40, "title": "失敗", "text": "可惡", "effects": {"mood": -10}}]}
    choice.update(choice_extra)
    return dict(events.FALLBACK_EVENT, id="gamble", weeks=[2], choices=[choice])


def test_outcome_event_is_valid():
    assert events.validate_event(outcome_event()) == []


@pytest.mark.parametrize("change", [
    {"effects": {"mood": 1}},                        # effects 和 outcomes 不能同時有
    {"outcomes": []},
    {"outcomes": [{"chance": 50, "title": "a", "effects": {"mood": 1}}]},   # 加起來不是 100
    {"outcomes": [{"chance": 100, "title": "", "effects": {"mood": 1}}]},
    {"outcomes": [{"chance": 100, "title": "a", "effects": {"luck": 1}}]},
    {"outcomes": [{"chance": 100.0, "title": "a", "effects": {"mood": 1}}]},
])
def test_invalid_outcomes_are_rejected(change):
    assert events.validate_event(outcome_event(**change))


def test_choice_without_effects_or_outcomes_is_rejected():
    event = dict(events.FALLBACK_EVENT, weeks=[2], choices=[{"label": "空"}])
    assert events.validate_event(event)


def test_pick_outcome_follows_chances():
    outcomes = outcome_event()["choices"][0]["outcomes"]
    picks = [events.pick_outcome(outcomes, make_rng(seed, "t"))["title"] for seed in range(2000)]
    assert 0.55 < picks.count("成功") / len(picks) < 0.65


def test_resolve_outcome_applies_one_result_and_shows_text(monkeypatch, tmp_path):
    path = tmp_path / "events.json"
    path.write_text(json.dumps([outcome_event()], ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(config, "EVENTS_PATH", path)
    state = GameState(phase=Phase.WEEK_EVENT, week=2, seed=7, current_event_id="gamble")
    mood = state.player.mood
    events.resolve_choice(state, 0)
    assert state.player.mood in (mood + 10, mood - 10)
    assert "【成功】" in state.last_message or "【失敗】" in state.last_message


def test_outcome_is_same_for_same_seed(monkeypatch, tmp_path):
    path = tmp_path / "events.json"
    path.write_text(json.dumps([outcome_event()], ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(config, "EVENTS_PATH", path)
    results = []
    for _ in range(2):
        state = GameState(phase=Phase.WEEK_EVENT, week=2, seed=7, current_event_id="gamble")
        events.resolve_choice(state, 0)
        results.append(state.player.mood)
    assert results[0] == results[1]



def event_page(event_id, message=""):
    from app import app
    from game.engine import new_game
    from game.models import Phase
    state = new_game()
    state.phase, state.week, state.current_event_id = Phase.WEEK_EVENT, 14, event_id
    state.last_message = message
    client = app.test_client()
    with client.session_transaction() as saved:
        saved["state"] = state.to_dict()
    return client.get("/").get_data(as_text=True)


def test_special_event_is_shown_as_overlay_card():
    """v2.8：special 事件（組員寫的突發事件）用假視窗顯示。"""
    page = event_page("member_maokong_night", "你選擇讀書：平時表現 +6")
    assert 'class="event-overlay"' in page and 'role="dialog"' in page
    assert "⚡ 突發事件" in page and "你要怎麼做？" in page
    assert "目前：體力" in page and "金錢" in page
    assert 'class="event-prev"' in page  # 剛才行動的結果也在卡片裡


def test_regular_event_uses_normal_page():
    page = event_page("christmas_gift_exchange")
    assert "event-overlay" not in page and "選擇本週回應" in page


def test_special_must_be_boolean():
    event = {"id": "x", "title": "t", "text": "t", "weeks": [1], "special": "yes",
             "choices": [{"label": "a", "effects": {"mood": 1}}]}
    assert "special 必須是 true 或 false。" in events.validate_event(event)


def test_special_event_result_shows_once_as_overlay():
    """v2.10：突發事件選完，下一頁用假視窗顯示結果，重新整理就消失。"""
    from app import app
    from game.engine import new_game
    state = new_game()
    state.phase, state.week, state.current_event_id = Phase.WEEK_EVENT, 14, "member_rain_10_percent"
    client = app.test_client()
    with client.session_transaction() as saved:
        saved["state"] = state.to_dict()
    client.post("/event", data={"choice_index": "1"})
    page = client.get("/").get_data(as_text=True)
    assert "⚡ 突發事件結果" in page and 'for="close-result"' in page
    assert "【" in page and 'class="delta' in page
    assert "⚡ 突發事件結果" not in client.get("/").get_data(as_text=True)


def test_regular_event_result_has_no_overlay():
    from app import app
    from game.engine import new_game
    state = new_game()
    state.phase, state.week, state.current_event_id = Phase.WEEK_EVENT, 14, "christmas_gift_exchange"
    client = app.test_client()
    with client.session_transaction() as saved:
        saved["state"] = state.to_dict()
    client.post("/event", data={"choice_index": "2"})
    assert "⚡ 突發事件結果" not in client.get("/").get_data(as_text=True)


def test_member_events_three_and_four_are_loaded():
    loaded = {e["id"]: e for e in events.load_events(config.EVENTS_PATH)}
    for event_id in ("member_rain_10_percent", "member_sunny_trap", "member_library_seat",
                     "member_campus_bus", "member_zhinan_lunch"):
        assert loaded[event_id]["special"] is True



def test_every_event_has_a_choice_anyone_can_pick():
    """沒錢的玩家也一定有選項可以按，不會卡在事件頁。"""
    for event in events.load_events(config.EVENTS_PATH):
        assert any(not c.get("require") for c in event["choices"]), event["id"]
