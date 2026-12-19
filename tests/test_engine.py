"""驗證骨幹、完整遊戲流程與 Flask 表單邊界。"""

import json

import pytest

from game import config, ending
from game.engine import SPECIAL_WEEKS, advance_phase, check_crisis, make_rng
from game.models import Course, GameState, Phase, Player


def registered_game(seed=123):
    """建立固定課表，讓後續測試集中檢查每週流程。"""
    from game import engine
    state = engine.new_game(seed)
    engine.register_courses(state, ["calc", "eng1", "prog", "econ", "astro"], "submit")
    assert state.phase == Phase.LOTTERY_RESULT
    engine.continue_after_lottery(state)
    assert state.phase == Phase.ADD_DROP
    engine.choose_add_drop_event(state, "2")
    engine.finish_add_drop(state)
    assert state.phase == Phase.WEEK_ACTION
    return state


def test_attend_sleep_path_reaches_ending():
    from game import engine, events
    state = registered_game()
    while state.phase != Phase.ENDING:
        if state.phase == Phase.WEEK_ACTION:
            engine.perform_action(state, "attend" if state.turn == 0 else "sleep")
        elif state.phase == Phase.WEEK_EVENT:
            event = events.current_event(state)
            choices = [i for i, c in enumerate(event["choices"])
                       if not events.check_require(state.player, c.get("require", {}))]
            engine.choose_event(state, str(choices[-1]))
        else:
            engine.continue_after_exam(state)
        state = GameState.from_dict(state.to_dict())
    assert state.week == 16
    assert state.player.action_log == ["sleep"] + ["attend", "sleep"] * 12
    assert len(state.total_scores) == 5


def test_missing_event_file_can_finish_whole_game(tmp_path, monkeypatch):
    from game import engine, events
    monkeypatch.setattr(config, "EVENTS_PATH", tmp_path / "deleted.json")
    for turn in config.TURNS:
        monkeypatch.setitem(turn, "event_chance", 1)
    state = registered_game()
    count = 0
    while state.phase != Phase.ENDING:
        if state.phase == Phase.WEEK_ACTION:
            engine.perform_action(state, "attend" if state.turn == 0 else "sleep")
        elif state.phase == Phase.WEEK_EVENT:
            assert events.current_event(state)["id"] == "fallback_quiet_week"
            engine.choose_event(state, "0")
            count += 1
        else:
            engine.continue_after_exam(state)
    assert state.week == 16 and count == 13


def test_wrong_turn_action_cannot_be_repeated(monkeypatch):
    from game import engine
    monkeypatch.setitem(config.TURNS[0], "event_chance", 0)
    state = registered_game()
    engine.perform_action(state, "attend")
    assert state.turn == 1
    before = state.player.to_dict()
    engine.perform_action(state, "attend")
    assert state.player.to_dict() == before
    state.player.money = 299
    engine.perform_action(state, "play")
    assert state.player.money == 299 and state.turn == 1


def test_action_crisis_stops_the_remaining_turn_flow():
    from game import engine
    state = registered_game()
    state.player.stamina = 5
    engine.perform_action(state, "study")
    assert state.phase == Phase.ENDING and state.player.stamina == 0
    assert state.player.action_log == [] and state.turn == 1


def test_course_load_uses_true_values():
    from game.actions import weekly_course_load
    player = Player(course_ids=["demo"])
    course = Course("demo", "測試課", "選修", 3, 4, 1, 8, 9, 9, 1)
    weekly_course_load(player, [course])
    assert (player.stress, player.ability, player.coursework) == (22, 1, 60 - config.COURSEWORK_DECAY)


def test_week_eight_calculates_each_selected_midterm():
    """進入第 8 週就有每科分數，之後平時表現改變也不重算期中考。"""
    from game import engine
    state = registered_game()
    state.week, state.phase, state.turn = 7, Phase.WEEK_EVENT, 1
    state.player.coursework = 75
    engine.advance_phase(state)
    assert (state.week, state.phase) == (8, Phase.MIDTERM)
    assert set(state.midterm_scores) == set(state.player.course_ids)
    assert all(type(score) is int and 0 <= score <= 100 for score in state.midterm_scores.values())
    assert state.final_scores == state.total_scores == {}
    saved = dict(state.midterm_scores)
    state.player.coursework = 0
    engine.get_view(state)
    assert state.midterm_scores == saved


def test_week_sixteen_calculates_each_final_and_total():
    """第 16 週使用當下平時表現產生期末及總成績，畫面重整不重算。"""
    from game import engine
    state = registered_game()
    state.midterm_scores = {course_id: 60 for course_id in state.player.course_ids}
    state.week, state.phase, state.turn = 15, Phase.WEEK_EVENT, 1
    state.player.coursework = 55
    engine.advance_phase(state)
    assert (state.week, state.phase) == (16, Phase.FINAL)
    assert set(state.final_scores) == set(state.total_scores) == set(state.player.course_ids)
    assert all(type(score) is int and 0 <= score <= 100 for score in state.total_scores.values())
    saved = state.to_dict()
    engine.get_view(state)
    engine.get_view(state)
    assert state.to_dict() == saved


@pytest.mark.parametrize("log,title", [
    ([], "開學即退場"), (["sleep", "study"], "圖書館地縛靈"),
    (["work", "play"], "校園打工仔"), (["play", "sleep"], "系上社交蝴蝶"),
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
    client.post("/new")
    client.post("/register", data={"course_ids": ["calc", "eng1", "prog", "econ", "astro"],
                                  "mode": "submit"})
    for _ in range(80):
        with client.session_transaction() as saved:
            state = GameState.from_dict(saved["state"])
        if state.phase == Phase.ENDING:
            break
        web_step(client, state)
    else:
        pytest.fail("80 次表單操作後仍未走到結局")
    page = client.get("/").get_data(as_text=True)
    assert state.week == 16 and "成績單" in page and "真相揭曉" in page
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
                           ("/register", {"mode": "submit"}), ("/continue", {})]:
        assert client.post(endpoint, data=data).status_code == 302
    with client.session_transaction() as saved:
        assert saved["state"]["phase"] == "START"


def test_web_missing_events_uses_fallback_to_the_end(tmp_path, monkeypatch):
    monkeypatch.setattr("game.engine.secrets.randbits", lambda bits: 123)
    monkeypatch.setattr(config, "EVENTS_PATH", tmp_path / "deleted.json")
    for turn in config.TURNS:
        monkeypatch.setitem(turn, "event_chance", 1)
    client = web_client()
    client.post("/new")
    client.post("/register", data={"course_ids": ["calc", "eng1", "prog", "econ", "astro"],
                                  "mode": "submit"})
    count = 0
    for _ in range(80):
        with client.session_transaction() as saved:
            state = GameState.from_dict(saved["state"])
        if state.phase == Phase.ENDING:
            break
        if state.phase == Phase.WEEK_EVENT:
            assert "平靜的一週" in client.get("/").get_data(as_text=True)
            count += 1
        web_step(client, state)
    assert state.phase == Phase.ENDING and state.week == 16 and count == 13


def test_action_stress_crisis_stops_before_cool_course_relief():
    from game.actions import do_action
    cool = Course("cool", "涼課", "選修", 2, 1, 9, 1, 1, 9, 1)
    state = GameState(phase=Phase.WEEK_ACTION, week=2, courses=[cool],
                      player=Player(stress=97, course_ids=["cool"]))
    do_action(state, "attend")
    assert state.player.stress == 100 and state.player.coursework == 64
    assert state.phase == Phase.ENDING and state.player.action_log == []
    assert state.crisis_reason == config.ENDINGS["burnout"]["description"]
    assert ending.decide_ending(state)["id"] == "burnout"


def test_dashboard_and_unaffordable_buttons_render_correctly():
    client = web_client()
    state = GameState(phase=Phase.WEEK_ACTION, week=2, turn=1, player=Player(money=299, stress=70))
    with client.session_transaction() as saved:
        saved["state"] = state.to_dict()
    page = client.get("/").get_data(as_text=True)
    assert 'class="fill danger"' in page
    assert 'disabled title="金錢不足 300"' in page
    state.phase = Phase.WEEK_EVENT
    state.current_event_id = "late_night_snack"
    state.player.money = 199
    with client.session_transaction() as saved:
        saved["state"] = state.to_dict()
    page = client.get("/").get_data(as_text=True)
    assert 'value="0" disabled' in page
    assert "金錢未達 200" in page


def test_web_reloading_event_does_not_change_state(monkeypatch):
    monkeypatch.setitem(config.TURNS[1], "event_chance", 1)
    monkeypatch.setattr("game.engine.secrets.randbits", lambda bits: 123)
    client = web_client()
    client.post("/new")
    client.post("/register", data={"course_ids": ["calc", "eng1", "prog", "econ", "astro"], "mode": "submit"})
    client.post("/lottery/continue")
    client.post("/add-drop/event", data={"choice_index": "2"})
    client.post("/add-drop/finish")
    client.post("/action", data={"action_id": "sleep"})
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
    assert (player.mood, player.money, player.coursework) == (60, 3000, 60)
    player.apply_effects({})
    assert (player.stamina, player.stress, player.ability) == (70, 28, 2)


def test_effects_keep_all_six_values_in_range():
    """防止負數或超出上限的效果讓玩家數值失去限制。"""
    player = Player()
    player.apply_effects({
        "stamina": -200, "stress": 200, "mood": 200,
        "money": -4000, "ability": -10, "coursework": -200,
    })
    assert (player.stamina, player.stress, player.mood) == (0, 100, 100)
    assert (player.money, player.ability, player.coursework) == (0, 0, 0)
    player.apply_effects({
        "stamina": 200, "stress": -200, "mood": -200,
        "money": 10000, "ability": 200, "coursework": 300,
    })
    assert (player.stamina, player.stress, player.mood) == (100, 0, 0)
    assert (player.money, player.ability, player.coursework) == (10000, 200, 100)


def test_players_do_not_share_lists():
    """防止一位玩家的選課與行動紀錄污染另一位玩家。"""
    first, second = Player(), Player()
    first.course_ids.append("calc")
    first.action_log.append("sleep")
    assert second.course_ids == []
    assert second.action_log == []


def test_session_round_trip_preserves_nested_objects():
    """防止存入 session 後遺失階段、評價值、事件與玩家紀錄。"""
    course = Course("calc", "微積分", "必修", 3, 4, 3, 8, 6, 1, 9)
    state = GameState(
        phase=Phase.WEEK_EVENT, week=3, seed=17,
        player=Player(coursework=73, course_ids=["calc"], action_log=["sleep"]),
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
    player = Player(course_ids=["calc"], action_log=["sleep"])
    saved = player.to_dict()
    restored = Player.from_dict(saved)
    saved["course_ids"].append("eng1")
    saved["action_log"].append("study")
    assert player.course_ids == restored.course_ids == ["calc"]
    assert player.action_log == restored.action_log == ["sleep"]


def test_phase_flow_reaches_ending_after_last_turn(monkeypatch):
    from game import engine
    for turn in config.TURNS:
        monkeypatch.setitem(turn, "event_chance", 0)
    state = GameState(seed=123)
    advance_phase(state)
    assert (state.phase, state.week) == (Phase.REGISTRATION, 1)
    advance_phase(state)
    assert state.phase == Phase.LOTTERY_RESULT
    advance_phase(state)
    assert state.phase == Phase.ADD_DROP and state.week == 2
    engine.choose_add_drop_event(state, "2")
    engine.finish_add_drop(state)
    for week in range(2, 17):
        if week in (8, 16):
            assert (state.phase, state.week) == (Phase.MIDTERM if week == 8 else Phase.FINAL, week)
            engine.continue_after_exam(state)
            continue
        assert (state.phase, state.week) == (Phase.WEEK_ACTION, week)
        if week != 2:
            assert state.turn == 0
            advance_phase(state)
        assert state.turn == 1
        advance_phase(state)
    assert (state.phase, state.week) == (Phase.ENDING, 16)
    advance_phase(state)
    assert (state.phase, state.week) == (Phase.ENDING, 16)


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
    from game.engine import next_turn
    monkeypatch.setattr(config, "LAST_WEEK", 5)
    state = GameState(phase=Phase.WEEK_EVENT, week=4, turn=1)
    next_turn(state)
    assert (state.phase, state.week) == (Phase.WEEK_ACTION, 5)
    state.turn = 1
    next_turn(state)
    assert (state.phase, state.week) == (Phase.ENDING, 5)


def test_special_week_mapping_is_used(monkeypatch):
    monkeypatch.setitem(SPECIAL_WEEKS, 3, Phase.ENDING)
    state = GameState(phase=Phase.WEEK_EVENT, week=2, turn=1)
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


def web_step(client, state):
    """透過真實表單完成一個行動、事件或考試步驟。"""
    from game import events
    page = client.get("/").get_data(as_text=True)
    if state.phase == Phase.LOTTERY_RESULT:
        assert "第 1 週｜選課結果公布" in page
        response = client.post("/lottery/continue")
    elif state.phase == Phase.ADD_DROP:
        assert "第 2 週｜加退選" in page
        if not state.add_event_done:
            response = client.post("/add-drop/event", data={"choice_index": "2"})
        else:
            response = client.post("/add-drop/finish")
    elif state.phase == Phase.WEEK_ACTION:
        label = "平日" if state.turn == 0 else "週末"
        assert f"第 {state.week} 週｜{label}" in page
        response = client.post("/action", data={"action_id": "attend" if state.turn == 0 else "sleep"})
    elif state.phase == Phase.WEEK_EVENT:
        assert "你要怎麼做？" in page or "選擇本週回應" in page  # 突發事件用假視窗，常規事件用一般頁
        event = events.current_event(state)
        available = [i for i, c in enumerate(event["choices"])
                     if not events.check_require(state.player, c.get("require", {}))]
        response = client.post("/event", data={"choice_index": str(available[-1])})
    else:
        title = "期中考週" if state.week == 8 else "期末考週"
        assert f"第 {state.week} 週｜{title}" in page
        response = client.post("/continue")
    assert response.status_code == 302
