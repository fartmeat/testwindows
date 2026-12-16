"""驗證點數、學分與必修限制，包含偽造的課程代號。"""

import pytest

from game import registration
from game.models import Course


@pytest.fixture
def catalog():
    return [
        Course("required", "必修課", "必修", 3, 5, 5, 5, 5, 5, 5),
        Course("a", "選修甲", "選修", 9, 1, 1, 1, 1, 1, 1),
        Course("b", "選修乙", "選修", 9, 9, 9, 9, 9, 9, 9),
        Course("c", "選修丙", "選修", 1, 9, 9, 9, 9, 9, 9),
    ]


@pytest.mark.parametrize("selected,error", [
    (["required"], "還差"),
    (["required", "a", "b"], "超過學分上限"),
    (["required", "b", "c", "a"], "超過學分上限"),
    (["a", "b"], "缺少必修"),
    (["required", "missing"], "不存在"),
    (["required", "a", "a"], "重複"),
])
def test_invalid_registration_has_clear_reason(catalog, selected, error):
    result = registration.validate_registration(selected, catalog)
    assert result.ok is False
    assert any(error in message for message in result.errors)


def test_normal_registration_succeeds(catalog):
    result = registration.validate_registration(["required", "a"], catalog)
    assert result.ok is True
    assert result.total_credits == 12
    assert result.total_cost == 10
    assert result.errors == []


def test_over_budget_warns_without_blocking_legal_credits(catalog):
    catalog[1].credits = catalog[2].credits = catalog[3].credits = 3
    result = registration.validate_registration(["required", "a", "b", "c"], catalog)
    assert result.ok and result.total_credits == 12
    assert result.over_budget == 10
    assert result.warnings == ["超出 10 點，選修課可能落選"]
    assert result.errors == []


def test_under_budget_has_no_warning(catalog):
    result = registration.validate_registration(["required", "a"], catalog)
    assert result.over_budget == 0 and result.warnings == []