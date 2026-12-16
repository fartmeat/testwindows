"""檢查課表是否符合點數、學分及必修規則。"""

from dataclasses import dataclass

from . import config
from .courses import calc_course_cost
from .models import Course


@dataclass
class RegistrationResult:
    """把試算結果放在一起，供後端及畫面共用。"""

    ok: bool
    total_cost: int
    total_credits: int
    errors: list[str]
    over_budget: int
    warnings: list[str]


def validate_registration(selected_ids: list[str], courses: list[Course]) -> RegistrationResult:
    """計算課表，列出所有問題；不修改玩家或自動補上必修。"""
    errors = []
    selected = set(selected_ids)
    known = {course.id for course in courses}
    if len(selected) != len(selected_ids):
        errors.append("課程代號重複，請重新選課。")
    if selected - known:
        errors.append("課程不存在：" + "、".join(sorted(selected - known)))
    chosen = [course for course in courses if course.id in selected]
    total_cost = sum(calc_course_cost(course) for course in chosen)
    total_credits = sum(course.credits for course in chosen)
    over_budget = max(0, total_cost - config.START_POINTS)
    warnings = [f"超出 {over_budget} 點，選修課可能落選"] if over_budget else []
    if total_credits < config.MIN_CREDITS:
        errors.append(f"還差 {config.MIN_CREDITS - total_credits} 學分才達最低 {config.MIN_CREDITS} 學分")
    if total_credits > config.MAX_CREDITS:
        errors.append(f"超過學分上限 {config.MAX_CREDITS}")
    missing = [course.name for course in courses
               if course.category == "必修" and course.id not in selected]
    if missing:
        errors.append("缺少必修：" + "、".join(missing))
    return RegistrationResult(not errors, total_cost, total_credits, errors, over_budget, warnings)
