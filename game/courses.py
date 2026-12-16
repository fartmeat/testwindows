"""讀取課程，產生學長姐評價，並計算選課點數。"""

import json
import random
from pathlib import Path

from . import config
from .models import Course


def valid_course(data: object) -> bool:
    """先檢查原始資料，避免壞掉的一筆資料影響整份課表。"""
    if not isinstance(data, dict):
        return False
    if not all(isinstance(data.get(key), str) and data[key].strip()
               for key in ("id", "name", "category")):
        return False
    if data["category"] not in ("必修", "選修", "通識"):
        return False
    if type(data.get("credits")) is not int or data["credits"] <= 0:
        return False
    return all(type(data.get(key)) is int
               and config.MIN_RATING <= data[key] <= config.MAX_RATING
               for key in ("true_sweet", "true_cool", "true_solid"))


def load_courses(path: str | Path) -> list[Course]:
    """讀取課表；先暫用真實值當評價，開局時再產生評價誤差。"""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        print("警告：課程檔案無法讀取，請檢查 courses.json。")
        return []
    if not isinstance(data, list):
        print("警告：課程資料最外層必須是清單。")
        return []
    courses = []
    seen = set()
    for row in data:
        if not valid_course(row) or row["id"] in seen:
            print("警告：略過格式錯誤或代號重複的課程。")
            continue
        values = {key: row[key] for key in
                  ("id", "name", "category", "credits", "true_sweet", "true_cool", "true_solid")}
        for suffix in ("sweet", "cool", "solid"):
            values["shown_" + suffix] = row["true_" + suffix]
        courses.append(Course(**values))
        seen.add(row["id"])
    return courses


def generate_reviews(courses: list[Course], rng: random.Random) -> None:
    """開局時產生三項評價；重整頁面不再抽一次。"""
    for course in courses:
        for suffix in ("sweet", "cool", "solid"):
            error = rng.randint(-config.REVIEW_ERROR, config.REVIEW_ERROR)
            value = getattr(course, "true_" + suffix) + error
            shown = max(config.MIN_RATING, min(config.MAX_RATING, value))
            setattr(course, "shown_" + suffix, shown)


def calc_course_cost(course: Course) -> int:
    """必修免費；其他課程只用評價甜度及涼度計算成本。"""
    if course.category == "必修":
        return 0
    return (config.BASE_COST + course.shown_sweet * config.SWEET_WEIGHT
            + course.shown_cool * config.COOL_WEIGHT)


def course_view(course: Course) -> dict:
    """只挑選畫面需要的欄位，避免把真實屬性放進課程表。"""
    return {
        "id": course.id, "name": course.name, "category": course.category,
        "credits": course.credits, "shown_sweet": course.shown_sweet,
        "shown_cool": course.shown_cool, "shown_solid": course.shown_solid,
        "cost": calc_course_cost(course),
    }
