"""驗證骨幹、完整遊戲流程與 Flask 表單邊界。"""

import json

import pytest

from game import config
from game.engine import SPECIAL_WEEKS, advance_phase, check_crisis, make_rng
from game.models import Course, GameState, Phase, Player


def registered_game(seed=123):
    """建立固定課表，讓後續測試集中檢查每週流程。"""
    from game import engine
    state = engine.new_game(seed)
    engine.register_courses(state, ["calc", "eng1", "prog", "econ", "astro"], "submit")
    assert state.phase == Phase.WEEK_ACTION
    return state


def test_rest_path_reaches_ending():
    from game import engine, events, ending
    state = registered_game()
    for week in (2, 3, 4):
        assert state.week == week
        engine.perform_action(state, "rest")
        assert state.phase == Phase.WEEK_EVENT
        event = events.current_event(state)
        engine.choose_event(state, str(len(event["choices"]) - 1))
    assert state.phase == Phase.ENDING
    assert state.player.action_log == ["rest", "rest", "rest"]
    assert ending.decide_ending(state)["title"] == "宿舍躺平大師"


def test_missing_event_file_can_finish_whole_game(tmp_path, monkeypatch):
    from game import engine, events
    monkeypatch.setattr(config, "EVENTS_PATH", tmp_path / "deleted.json")
    state = registered_game()
    for _ in range(3):
        engine.perform_action(state, "rest")
        assert events.current_event(state)["id"] == "fallback_quiet_week"
        engine.choose_event(state, "0")
    assert state.phase == Phase.ENDING


def test_action_cannot_be_used_twice_or_without_money():
    from game import engine
    state = registered_game()
    state.player.money = 399
    before = state.player.to_dict()
    engine.perform_action(state, "social")
    assert state.player.to_dict() == before
    assert state.phase == Phase.WEEK_ACTION
    engine.perform_action(state, "rest")
    after = state.player.to_dict()
    engine.perform_action(state, "rest")
    assert state.player.to_dict() == after


def test_action_crisis_is_not_erased_by_course_relief():
    from game import engine
    state = registered_game()
    state.player.stamina = 10
    engine.perform_action(state, "study")
    assert state.phase == Phase.ENDING
    assert state.player.stamina == 0


def test_course_load_uses_true_values():
    from game.actions import weekly_course_load
    player = Player(course_ids=["demo"])
    course = Course("demo", "測試課", "選修", 3, 4, 1, 8, 9, 9, 1)
    weekly_course_load(player, [course])
    assert (player.stress, player.ability) == (22, 1)


@pytest.mark.parametrize("log,title", [
    ([], "開學即退場"), (["rest", "study"], "圖書館地縛靈"),
    (["work", "social"], "校園打工仔"), (["social", "rest"], "系上社交蝴蝶"),
])
def test_ending_ties_follow_spec(log, title):
    from game.ending import decide_ending
    state = GameState(phase=Phase.ENDING, player=Player(action_log=log))
    assert decide_ending(state)["title"] == title


def web_client():
    """回傳真正的 Flask 測試客戶端，不啟動外部伺服器。"""
    from app import app
    app.config.update(TESTING=True)
    return app.test_client()


def test_unimplemented_post_shows_function_name_after_redirect(monkeypatch):
    """讓引擎拋出 TODO，確認表單仍轉址並顯示友善訊息。"""
    def unfinished_new_game():
        raise NotImplementedError("測試尚未完成的功能")

    monkeypatch.setattr("game.engine.new_game", unfinished_new_game)
    client = web_client()
    response = client.post("/new")
    assert response.status_code == 302
    page = client.get(response.headers["Location"])
    assert page.status_code == 200
    assert "這個功能還沒實作：unfinished_new_game" in page.get_data(as_text=True)
    assert client.get("/").status_code == 200


def test_unimplemented_get_uses_safe_template(monkeypatch):
    """頁面資料本身未完成時，也不能在錯誤處理裡再次呼叫該功能。"""
    from game import engine
    original_view = engine.get_view

    def unfinished_view(state):
        if state.phase != Phase.START:
            raise NotImplementedError("測試尚未完成的頁面")
        return original_view(state)

    monkeypatch.setattr(engine, "get_view", unfinished_view)
    client = web_client()
    with client.session_transaction() as saved:
        saved["state"] = GameState(phase=Phase.WEEK_ACTION, week=2).to_dict()
    page = client.get("/")
    assert page.status_code == 200
    assert "這個功能還沒實作：unfinished_view" in page.get_data(as_text=True)


def test_web_can_play_from_start_to_ending_and_reset(monkeypatch):
    monkeypatch.setattr("game.engine.secrets.randbits", lambda bits: 123)
    client = web_client()
    assert "開始新學期" in client.get("/").get_data(as_text=True)
    assert client.post("/new").status_code == 302
    selection = {"course_ids": ["calc", "eng1", "prog", "econ", "astro"], "mode": "submit"}
    assert client.post("/register", data=selection).status_code == 302
    for _ in range(3):
        assert client.post("/action", data={"action_id": "rest"}).status_code == 302
        page = client.get("/").get_data(as_text=True)
        assert "選擇本週回應" in page
        assert client.post("/event", data={"choice_index": "1"}).status_code == 302
    page = client.get("/").get_data(as_text=True)
    assert "Demo 結束" in page and "宿舍躺平大師" in page
    assert "true_sweet" not in page and "真實甜度" not in page
    assert client.post("/reset").status_code == 302
    assert "開始新學期" in client.get("/").get_data(as_text=True)


def test_web_invalid_submission_and_preview_stay_on_registration(monkeypatch):
    monkeypatch.setattr("game.engine.secrets.randbits", lambda bits: 123)
    client = web_client()
    client.post("/new")
    client.post("/register", data={"course_ids": ["calc"], "mode": "submit"})
    page = client.get("/").get_data(as_text=True)
    assert "缺少必修" in page and "disabled" in page
    client.post("/register", data={"course_ids": ["calc", "eng1", "prog", "econ", "astro"], "mode": "preview"})
    with client.session_transaction() as saved:
        assert saved["state"]["phase"] == "REGISTRATION"
    assert "試算完成" in client.get("/").get_data(as_text=True)


def test_invalid_event_index_and_wrong_phase_do_not_crash():
    client = web_client()
    for endpoint, data in [("/action", {"action_id": "study"}),
                           ("/event", {"choice_index": "bad"}),
                           ("/register", {"mode": "submit"})]:
        assert client.post(endpoint, data=data).status_code == 302
    with client.session_transaction() as saved:
        assert saved["state"]["phase"] == "START"


def test_web_missing_events_uses_fallback_to_the_end(tmp_path, monkeypatch):
    monkeypatch.setattr("game.engine.secrets.randbits", lambda bits: 123)
    monkeypatch.setattr(config, "EVENTS_PATH", tmp_path / "deleted.json")
    client = web_client()
    client.post("/new")
    client.post("/register", data={"course_ids": ["calc", "eng1", "prog", "econ", "astro"], "mode": "submit"})
    for _ in range(3):
        client.post("/action", data={"action_id": "rest"})
        assert "平靜的一週" in client.get("/").get_data(as_text=True)
        assert client.post("/event", data={"choice_index": "0"}).status_code == 302
    assert "宿舍躺平大師" in client.get("/").get_data(as_text=True)


def test_action_stress_crisis_remains_after_cool_course_relief():
    from game.actions import do_action
    cool = Course("cool", "涼課", "選修", 2, 1, 9, 1, 1, 9, 1)
    state = GameState(phase=Phase.WEEK_ACTION, week=2, courses=[cool],
                      player=Player(stress=92, course_ids=["cool"]))
    do_action(state, "study")
    assert state.player.stress == 98
    assert state.phase == Phase.ENDING
    assert "壓力" in state.crisis_reason


def test_dashboard_and_unaffordable_buttons_render_correctly():
    client = web_client()
    state = GameState(phase=Phase.WEEK_ACTION, week=2, player=Player(money=399, stress=70))
    with client.session_transaction() as saved:
        saved["state"] = state.to_dict()
    page = client.get("/").get_data(as_text=True)
    assert 'class="fill danger"' in page
    assert 'disabled title="金錢不足 400"' in page
    state.phase = Phase.WEEK_EVENT
    state.current_event_id = "late_night_snack"
    state.player.money = 199
    with client.session_transaction() as saved:
        saved["state"] = state.to_dict()
    page = client.get("/").get_data(as_text=True)
    assert 'value="0" disabled' in page
    assert "金錢未達 200" in page


def test_web_reloading_event_does_not_change_state(monkeypatch):
    monkeypatch.setattr("game.engine.secrets.randbits", lambda bits: 123)
    client = web_client()
    client.post("/new")
    client.post("/register", data={"course_ids": ["calc", "eng1", "prog", "econ", "astro"], "mode": "submit"})
    client.post("/action", data={"action_id": "rest"})
    first = client.get("/").get_data(as_text=True)
    with client.session_transaction() as saved:
        state = saved["state"]
    assert client.get("/").get_data(as_text=True) == first
    with client.session_transaction() as saved:
        assert saved["state"] == state


def test_effects_add_to_current_values():
    """防止把效果直接當成新數值，或改動沒有列在效果裡的欄位。"""
    player = Player()
    player.apply_effects({"stamina": -10, "stress": 8, "ability": 2})
    assert (player.stamina, player.stress, player.ability) == (70, 28, 2)
    assert (player.mood, player.money, player.study_hours) == (60, 3000, 0)
    player.apply_effects({})
    assert (player.stamina, player.stress, player.ability) == (70, 28, 2)


def test_effects_keep_all_six_values_in_range():
    """防止負數或超出上限的效果讓玩家數值失去限制。"""
    player = Player()
    player.apply_effects({
        "stamina": -200, "stress": 200, "mood": 200,
        "money": -4000, "ability": -10, "study_hours": -10,
    })
    assert (player.stamina, player.stress, player.mood) == (0, 100, 100)
    assert (player.money, player.ability, player.study_hours) == (0, 0, 0)
    player.apply_effects({
        "stamina": 200, "stress": -200, "mood": -200,
        "money": 10000, "ability": 200, "study_hours": 300,
    })
    assert (player.stamina, player.stress, player.mood) == (100, 0, 0)
    assert (player.money, player.ability, player.study_hours) == (10000, 200, 300)


def test_players_do_not_share_lists():
    """防止一位玩家的選課與行動紀錄污染另一位玩家。"""
    first, second = Player(), Player()
    first.course_ids.append("calc")
    first.action_log.append("rest")
    assert second.course_ids == []
    assert second.action_log == []


def test_session_round_trip_preserves_nested_objects():
    """防止存入 session 後遺失階段、評價值、事件與玩家紀錄。"""
    course = Course("calc", "微積分", "必修", 3, 4, 3, 8, 6, 1, 9)
    state = GameState(
        phase=Phase.WEEK_EVENT, week=3, seed=17,
        player=Player(course_ids=["calc"], action_log=["rest"]),
        courses=[course], current_event_id="late_night_snack",
        last_message="睡了一覺。", crisis_reason=None, leftover_points=23,
    )
    saved = json.loads(json.dumps(state.to_dict()))
    restored = GameState.from_dict(saved)
    assert restored == state
    assert isinstance(restored.phase, Phase)
    assert isinstance(restored.player, Player)
    assert isinstance(restored.courses[0], Course)


def test_serialized_lists_are_independent():
    """防止修改存檔字典時，連原本的玩家也跟著改變。"""
    player = Player(course_ids=["calc"], action_log=["rest"])
    saved = player.to_dict()
    restored = Player.from_dict(saved)
    saved["course_ids"].append("eng1")
    saved["action_log"].append("study")
    assert player.course_ids == restored.course_ids == ["calc"]
    assert player.action_log == restored.action_log == ["rest"]


def test_phase_flow_reaches_ending_after_last_event():
    """防止第 4 週事件尚未完成就結束，或意外多出第 5 週。"""
    state = GameState(seed=123)
    advance_phase(state)
    assert (state.phase, state.week) == (Phase.REGISTRATION, 1)
    advance_phase(state)
    for week in (2, 3, 4):
        assert (state.phase, state.week) == (Phase.WEEK_ACTION, week)
        advance_phase(state)
        assert (state.phase, state.week) == (Phase.WEEK_EVENT, week)
        state.current_event_id = "late_night_snack"
        advance_phase(state)
        assert state.current_event_id is None
    assert (state.phase, state.week) == (Phase.ENDING, 4)
    advance_phase(state)
    assert (state.phase, state.week) == (Phase.ENDING, 4)


@pytest.mark.parametrize("effects", [{"stamina": -80}, {"stress": 80}])
def test_crisis_immediately_ends_game(effects):
    """防止體力歸零或壓力滿值後，仍然可以繼續下一階段。"""
    state = GameState(phase=Phase.WEEK_ACTION, week=2)
    state.player.apply_effects(effects)
    assert check_crisis(state) is True
    assert state.phase == Phase.ENDING
    assert state.crisis_reason
    advance_phase(state)
    assert (state.phase, state.week) == (Phase.ENDING, 2)


def test_healthy_boundary_is_not_crisis():
    state = GameState(player=Player(stamina=1, stress=99))
    assert check_crisis(state) is False
    assert state.phase == Phase.START
    assert state.crisis_reason is None


def test_last_week_is_configurable(monkeypatch):
    monkeypatch.setattr(config, "DEMO_LAST_WEEK", 5)
    state = GameState(phase=Phase.WEEK_EVENT, week=4)
    advance_phase(state)
    assert (state.phase, state.week) == (Phase.WEEK_ACTION, 5)
    advance_phase(state)
    advance_phase(state)
    assert (state.phase, state.week) == (Phase.ENDING, 5)


def test_special_week_mapping_is_used(monkeypatch):
    monkeypatch.setitem(SPECIAL_WEEKS, 3, Phase.ENDING)
    state = GameState(phase=Phase.WEEK_EVENT, week=2)
    advance_phase(state)
    assert (state.phase, state.week) == (Phase.ENDING, 3)


def test_rng_is_reproducible_for_same_seed_and_tags():
    """防止重新整理或其他用途的抽籤改變同一週的亂數。"""
    first = make_rng(123, "event", 2)
    expected = [first.randint(1, 1000000) for _ in range(10)]
    make_rng(123, "review").randint(1, 1000000)
    again = make_rng(123, "event", 2)
    assert [again.randint(1, 1000000) for _ in range(10)] == expected
    other = make_rng(123, "event", 3)
    assert [other.randint(1, 1000000) for _ in range(10)] != expected
