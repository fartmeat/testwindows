"""驗證五種結局優先順序、成績單與真實屬性揭曉。"""

import pytest

from app import app
from game import config, ending, engine
from game.models import Course, GameState, Phase, Player


def ending_state(scores=None, stamina=80, stress=20):
    """建立有上升、下降及相同評價的已選課程，另放一門未選課。"""
    courses = [
        Course("a", "課程甲", "選修", 3, 8, 4, 5, 6, 7, 5),
        Course("b", "課程乙", "選修", 1, 5, 5, 5, 5, 5, 5),
        Course("unused", "未選的課", "通識", 2, 9, 9, 9, 1, 1, 1),
    ]
    return GameState(phase=Phase.ENDING, week=16, courses=courses,
                     # 心情 50：避開人生勝利組（≥60）、卷到沒朋友（<30）與風雲人物（≥80）。
                     player=Player(stamina=stamina, stress=stress, coursework=70, mood=50,
                                   course_ids=["a", "b"], action_log=["sleep"]),
                     midterm_scores={"a": 80, "b": 50}, final_scores={"a": 90, "b": 55},
                     total_scores={"a": 60, "b": 60} if scores is None else scores)


@pytest.mark.parametrize("stamina,stress,scores,ending_id,name,description", [
    (0, 100, {"a": 59, "b": 59}, "hospital", "保健中心常客", "體力透支被送進醫院，這學期只能辦休學了。"),
    (80, 100, {"a": 59, "b": 59}, "burnout", "壓力爆表", "你決定先休學一學期，好好照顧自己。"),
    (80, 20, {"a": 90, "b": 59}, "summer_school", "暑修預定", "有科目沒過，這個暑假要在學校度過了。"),
    (80, 20, {"a": 80, "b": 80}, "honor", "書卷獎候選人", "成績亮眼，系辦公告欄上可能會出現你的名字。"),
    (80, 20, {"a": 60, "b": 60}, "normal", "平安度過", "不算完美，但你撐過了這 16 週。"),
])
def test_five_endings(stamina, stress, scores, ending_id, name, description):
    result = ending.decide_ending(ending_state(scores, stamina, stress))
    assert (result["id"], result["name"], result["description"]) == (ending_id, name, description)
    assert result["title"] == "宿舍躺平大師"


def test_failed_course_beats_high_gpa():
    state = ending_state({"a": 90, "b": 59})
    state.courses[0].credits = 6
    assert ending.decide_ending(state)["id"] == "summer_school"


def test_honor_threshold_comes_from_config(monkeypatch):
    state = ending_state({"a": 80, "b": 80})
    assert ending.decide_ending(state)["id"] == "honor"
    monkeypatch.setitem(config.ENDINGS["honor"], "gpa_threshold", 4.2)
    assert ending.decide_ending(state)["id"] == "normal"


def test_report_uses_pass_boundary_and_credit_weighted_gpa():
    result = ending.decide_ending(ending_state({"a": 90, "b": 59}))
    assert result["show_report"] is True
    assert result["gpa"] == 3.48
    assert result["earned_credits"] == 3
    rows = result["report_courses"]
    assert [row["name"] for row in rows] == ["課程甲", "課程乙"]
    assert [row["coursework"] for row in rows] == [70, 70]
    assert [row["grade"] for row in rows] == ["A+", "D"]
    assert [row["failed"] for row in rows] == [False, True]
    assert ending.decide_ending(ending_state())["earned_credits"] == 4


def test_report_and_truth_render_with_required_colors():
    client = app.test_client()
    with client.session_transaction() as saved:
        saved["state"] = ending_state({"a": 90, "b": 59}).to_dict()
    response = client.get("/")
    page = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "暑修預定" in page and "宿舍躺平大師" in page
    assert "成績單" in page and "學期 GPA：3.48" in page and "修得學分：3" in page
    assert 'class="failed"' in page
    assert "學長姐的評價，跟你想的一樣嗎？" in page
    assert 'class="truth-up">6 → 8 ▲' in page
    assert 'class="truth-down">7 → 4 ▼' in page
    assert "5 → 5" in page and "5 → 5 ▲" not in page and "5 → 5 ▼" not in page
    assert "未選的課" not in page
    assert "Demo 版到此結束" not in page


@pytest.mark.parametrize("stamina,stress,ending_id", [(0, 20, "hospital"), (80, 100, "burnout")])
def test_crisis_hides_report_even_when_old_scores_exist(stamina, stress, ending_id):
    state = ending_state({"a": 90, "b": 90}, stamina, stress)
    assert engine.check_crisis(state) is True
    result = ending.decide_ending(state)
    assert result["id"] == ending_id and result["show_report"] is False
    assert result["report_courses"] == [] and result["gpa"] is None
    assert state.crisis_reason == config.ENDINGS[ending_id]["description"]
    client = app.test_client()
    with client.session_transaction() as saved:
        saved["state"] = state.to_dict()
    page = client.get("/").get_data(as_text=True)
    assert "成績單" not in page and "學期 GPA" not in page
    assert "真相揭曉" in page and "6 → 8 ▲" in page
    assert "完整版" not in page


def test_recorded_stress_crisis_is_not_undone_by_course_relief():
    state = ending_state(stress=100)
    engine.check_crisis(state)
    state.player.apply_effects({"stress": -2})
    assert state.player.stress == 98
    assert ending.decide_ending(state)["id"] == "burnout"


def test_early_crisis_without_courses_still_shows_truth_section():
    state = GameState(player=Player(stamina=0))
    engine.check_crisis(state)
    client = app.test_client()
    with client.session_transaction() as saved:
        saved["state"] = state.to_dict()
    response = client.get("/")
    assert response.status_code == 200
    page = response.get_data(as_text=True)
    assert "保健中心常客" in page and "開學即退場" in page
    assert "真相揭曉" in page and "成績單" not in page


def test_missing_scores_are_not_fabricated_as_zero():
    state = ending_state({"a": 60})
    state.midterm_scores = {}
    state.final_scores = {}
    result = ending.decide_ending(state)
    assert result["id"] == "normal"
    assert result["report_courses"][0]["midterm"] is None
    assert result["report_courses"][1]["total"] is None
    assert result["earned_credits"] == 3


@pytest.mark.parametrize("log,title", [
    (["attend", "study", "sleep"], "圖書館地縛靈"),
    (["skip", "sleep", "parttime"], "宿舍躺平大師"),
    (["parttime", "work", "attend"], "校園打工仔"),
    (["play", "sleep"], "系上社交蝴蝶"),
    (["unknown"], "開學即退場"),
])
def test_title_counts_action_categories(log, title):
    state = ending_state()
    state.player.action_log = log
    assert ending.action_title(state) == title



@pytest.mark.parametrize("changes,scores,ending_id", [
    ({"mood": 65, "money": 2500}, {"a": 75, "b": 75}, "life_winner"),
    ({"ability": 85}, {"a": 60, "b": 60}, "hidden_master"),
    ({"mood": 20}, {"a": 90, "b": 90}, "lonely_honor"),
    ({"mood": 85}, {"a": 60, "b": 60}, "popular"),
    ({"money": 5200}, {"a": 60, "b": 60}, "rich"),
    ({"ability": 85, "mood": 85, "money": 9000}, {"a": 59, "b": 90}, "summer_school"),
])
def test_new_endings_and_priority(changes, scores, ending_id):
    state = ending_state(scores)
    for key, value in changes.items():
        setattr(state.player, key, value)
    assert ending.decide_ending(state)["id"] == ending_id


def test_near_miss_hints():
    state = ending_state({"a": 60, "b": 60})
    state.player.mood = 75  # 風雲人物門檻 80
    hints = ending.decide_ending(state)["near_misses"]
    assert any("心情再 5 點" in hint and "系上風雲人物" in hint for hint in hints)
    failed = ending.decide_ending(ending_state({"a": 57, "b": 90}))
    assert failed["near_misses"] == ["最低的一科只差 3 分就及格了！"]
    crisis = ending.decide_ending(ending_state(stamina=0))
    assert crisis["near_misses"] == []
