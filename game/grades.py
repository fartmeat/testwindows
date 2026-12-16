"""依 SPEC v2 計算每科考試、總成績、等第及學分加權 GPA。"""

from decimal import Decimal, ROUND_HALF_UP
import random

from . import config
from .engine import make_rng
from .models import Course, GameState


def round_half_up(value: int | float | Decimal, places: int = 0) -> Decimal:
    """使用一般四捨五入，避免 Python round 在剛好一半時採用偶數。"""
    unit = Decimal("1").scaleb(-places)
    return Decimal(str(value)).quantize(unit, rounding=ROUND_HALF_UP)


def calc_exam_score(course: Course, coursework: int, rng: random.Random) -> int:
    """依平時表現、真實甜度及傳入亂數算單科分數，限制在 0～100。"""
    score = (Decimal(str(config.EXAM_BASE))
             + Decimal(coursework) * Decimal(str(config.EXAM_COURSEWORK_WEIGHT))
             + Decimal(course.true_sweet) * Decimal(str(config.EXAM_SWEET_WEIGHT))
             + rng.randint(-config.EXAM_RANDOM, config.EXAM_RANDOM))
    return max(config.MIN_SCORE, min(config.MAX_SCORE, int(round_half_up(score))))


def calc_exam_scores(state: GameState) -> dict[str, int]:
    """只算已選課程，每科使用各自固定的考試亂數，不修改遊戲狀態。"""
    scores = {}
    for course in state.courses:
        if course.id in state.player.course_ids:
            rng = make_rng(state.seed, "exam", state.week, course.id)
            scores[course.id] = calc_exam_score(course, state.player.coursework, rng)
    return scores


def calc_total_scores(state: GameState) -> dict[str, int]:
    """以期末當下的平時表現加權；缺少任一次考試的科目暫不產生總成績。"""
    totals = {}
    for course in state.courses:
        course_id = course.id
        if (course_id not in state.player.course_ids or course_id not in state.midterm_scores
                or course_id not in state.final_scores):
            continue
        values = {"coursework": state.player.coursework,
                  "midterm": state.midterm_scores[course_id], "final": state.final_scores[course_id]}
        score = sum(Decimal(values[name]) * Decimal(str(weight))
                    for name, weight in config.GRADE_WEIGHTS.items())
        totals[course_id] = int(round_half_up(score))
    return totals


def score_to_grade(score: int) -> tuple[str, float]:
    """由高至低檢查 GRADE_TABLE，回傳第一個符合的等第與績分。"""
    for minimum, grade, points in config.GRADE_TABLE:
        if score >= minimum:
            return grade, points
    return config.GRADE_TABLE[-1][1:]


def calc_gpa(scores: dict[str, int], courses: list[Course]) -> float:
    """僅以有分數的已知課程計算學分加權 GPA，四捨五入至小數第 2 位。"""
    chosen = [course for course in courses if course.id in scores]
    credits = sum(course.credits for course in chosen)
    if credits == 0:
        return 0.0
    weighted = sum(Decimal(str(score_to_grade(scores[course.id])[1])) * course.credits
                   for course in chosen)
    return float(round_half_up(weighted / credits, 2))
