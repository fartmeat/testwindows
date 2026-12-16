"""驗證課程資料、評價誤差與點數成本。"""

import json

import pytest

from game import config, courses
from game.engine import make_rng
from game.models import Course


@pytest.mark.parametrize("category,expected", [("必修", 0), ("選修", 39)])
def test_cost_uses_shown_values_and_required_is_free(category, expected):
    course = Course("demo", "測試課", category, 3, 1, 1, 9, 8, 5, 1)
    assert courses.calc_course_cost(course) == expected
    course.shown_solid = 9
    assert courses.calc_course_cost(course) == expected


def test_reviews_stay_in_range_and_are_reproducible():
    first = courses.load_courses(config.COURSES_PATH)
    second = courses.load_courses(config.COURSES_PATH)
    courses.generate_reviews(first, make_rng(123, "review"))
    courses.generate_reviews(second, make_rng(123, "review"))
    assert len(first) == 8
    assert first == second
    for course in first:
        for suffix in ("sweet", "cool", "solid"):
            shown = getattr(course, "shown_" + suffix)
            true = getattr(course, "true_" + suffix)
            assert 1 <= shown <= 9
            assert abs(shown - true) <= 2


def test_bad_course_is_skipped_with_warning(tmp_path, capsys):
    path = tmp_path / "courses.json"
    good = {"id": "demo", "name": "測試課", "category": "必修",
            "credits": 3, "true_sweet": 4, "true_cool": 3, "true_solid": 8}
    path.write_text(json.dumps([good, {"id": "broken"}, good]), encoding="utf-8")
    assert [c.id for c in courses.load_courses(path)] == ["demo"]
    assert "警告" in capsys.readouterr().out


@pytest.mark.parametrize("content", ["{", "{}", "null", "[null, 1]"])
def test_broken_course_file_does_not_crash(tmp_path, content):
    path = tmp_path / "courses.json"
    path.write_text(content, encoding="utf-8")
    assert courses.load_courses(path) == []
