"""依 SPEC v2 第 3 節驗證分數、等第、學分加權與四捨五入。"""

import json
from decimal import Decimal
import random

import pytest

from app import app
from game import config, engine, grades
from game.models import Course, GameState, Phase, Player


def sample_course(course_id="a", credits=3, sweet=4):
    """顯示評價故意與真實甜度不同，避免公式錯用評價仍通過。"""
    return Course(course_id, "測試課", "選修", credits, sweet, 3, 8, 9, 9, 9)


@pytest.mark.parametrize("score,grade,points", [
    (100, "A+", 4.3), (90, "A+", 4.3), (89, "A", 4.0), (85, "A", 4.0),
    (84, "A-", 3.7), (80, "A-", 3.7), (79, "B+", 3.3), (77, "B+", 3.3),
    (76, "B", 3.0), (73, "B", 3.0), (72, "B-", 2.7), (70, "B-", 2.7),
    (69, "C+", 2.3), (67, "C+", 2.3), (66, "C", 2.0), (63, "C", 2.0),
    (62, "C-", 1.7), (60, "C-", 1.7), (59, "D", 1.0), (50, "D", 1.0),
    (49, "E", 0.0), (1, "E", 0.0), (0, "X", 0.0),
])
def test_grade_boundaries(score, grade, points):
    assert grades.score_to_grade(score) == (grade, points)


def test_gpa_is_credit_weighted_and_rounds_half_up():
    courses = [sample_course("a", 3), sample_course("b", 1)]
    # 手算：（4.3×3＋1.0×1）÷4＝3.475，四捨五入為 3.48。
    assert grades.calc_gpa({"a": 90, "b": 59}, courses) == 3.48


def test_gpa_uses_only_known_courses_with_scores():
    courses = [sample_course("a", 3), sample_course("b", 1)]
    assert grades.calc_gpa({"a": 85, "unknown": 100}, courses) == 4.0
    assert grades.calc_gpa({}, courses) == 0.0


@pytest.mark.parametrize("value,places,expected", [
    (Decimal("60.5"), 0, Decimal("61")),
    (Decimal("3.475"), 2, Decimal("3.48")),
])
def test_rounding_is_conventional_half_up(value, places, expected):
    assert grades.round_half_up(value, places) == expected


def test_exam_formula_uses_real_sweetness_and_given_rng():
    course = sample_course(sweet=4)
    # seed 123 的第一個 randint(-5, 5) 為 -5；50＋60×0.25＋4×3－5＝72。
    assert grades.calc_exam_score(course, 60, random.Random(123)) == 72


@pytest.mark.parametrize("base,expected", [(-1000, 0), (1000, 100)])
def test_exam_score_clamps_both_boundaries(monkeypatch, base, expected):
    monkeypatch.setattr(config, "EXAM_BASE", base)
    assert grades.calc_exam_score(sample_course(), 60, random.Random(123)) == expected


@pytest.mark.parametrize("coursework", [0, 60, 100])
def test_exam_scores_always_in_range(coursework):
    for seed in range(30):
        score = grades.calc_exam_score(sample_course(sweet=9), coursework, random.Random(seed))
        assert type(score) is int and 0 <= score <= 100


def test_each_selected_course_has_its_own_repeatable_rng():
    first = sample_course("a")
    second = sample_course("b")
    state = GameState(seed=123, week=8, player=Player(course_ids=["a", "b"]),
                      courses=[first, second, sample_course("unselected")])
    scores = grades.calc_exam_scores(state)
    assert set(scores) == {"a", "b"}
    for course in (first, second):
        rng = engine.make_rng(123, "exam", 8, course.id)
        assert scores[course.id] == grades.calc_exam_score(course, 60, rng)
    state.courses.reverse()
    assert grades.calc_exam_scores(state) == scores


def test_total_formula_uses_final_coursework_and_rounds_half_up():
    state = GameState(player=Player(coursework=55, course_ids=["a"]),
                      courses=[sample_course()], midterm_scores={"a": 60}, final_scores={"a": 70})
    # 手算：55×0.3＋60×0.3＋70×0.4＝62.5，四捨五入為 63。
    assert grades.calc_total_scores(state) == {"a": 63}
    state.player.coursework = 65
    assert grades.calc_total_scores(state) == {"a": 66}


def test_incomplete_exams_do_not_create_invented_totals():
    state = GameState(player=Player(course_ids=["a", "b"]),
                      courses=[sample_course("a"), sample_course("b")],
                      midterm_scores={"a": 60}, final_scores={"a": 70, "b": 80})
    assert grades.calc_total_scores(state) == {"a": 64}


def test_grade_maps_round_trip_and_do_not_share_storage():
    first, second = GameState(), GameState()
    first.midterm_scores["a"] = 70
    first.final_scores["a"] = 80
    first.total_scores["a"] = 75
    saved = json.loads(json.dumps(first.to_dict()))
    restored = GameState.from_dict(saved)
    assert restored == first
    saved["midterm_scores"]["a"] = 1
    saved["final_scores"]["a"] = 2
    saved["total_scores"]["a"] = 3
    assert (restored.midterm_scores["a"], restored.final_scores["a"], restored.total_scores["a"]) == (70, 80, 75)
    assert second.midterm_scores == second.final_scores == second.total_scores == {}


def test_previous_save_without_grade_fields_can_still_load():
    saved = GameState().to_dict()
    for key in ("midterm_scores", "final_scores", "total_scores"):
        saved.pop(key)
    restored = GameState.from_dict(saved)
    assert restored.midterm_scores == restored.final_scores == restored.total_scores == {}


def test_midterm_page_shows_scores_grades_and_credit_weighted_gpa():
    state = GameState(phase=Phase.MIDTERM, week=8,
                      player=Player(course_ids=["a", "b"]),
                      courses=[sample_course("a", 3), sample_course("b", 1)],
                      midterm_scores={"a": 90, "b": 59})
    client = app.test_client()
    with client.session_transaction() as saved:
        saved["state"] = state.to_dict()
    response = client.get("/")
    page = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "第 8 週｜期中考週" in page
    assert "期中考分數" in page and "等第" in page
    assert "<td>90</td>" in page and "<td>A+</td>" in page
    assert "<td>59</td>" in page and "<td>D</td>" in page
    assert "期中 GPA：3.48" in page and "考試週壓力 +10" in page
    assert client.post("/continue").status_code == 302
    with client.session_transaction() as saved:
        assert (saved["state"]["phase"], saved["state"]["week"]) == ("WEEK_ACTION", 9)


def test_final_page_shows_final_score_and_ending_route():
    state = GameState(phase=Phase.FINAL, week=16,
                      player=Player(course_ids=["a"]), courses=[sample_course()],
                      midterm_scores={"a": 80}, final_scores={"a": 90}, total_scores={"a": 78})
    client = app.test_client()
    with client.session_transaction() as saved:
        saved["state"] = state.to_dict()
    response = client.get("/")
    page = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "第 16 週｜期末考週" in page
    assert "期末考分數" in page and "<td>90</td>" in page
    assert "查看成績單" in page
    assert client.post("/continue").status_code == 302
    with client.session_transaction() as saved:
        assert saved["state"]["phase"] == "ENDING"
    assert "成績單" in client.get("/").get_data(as_text=True)
