"""依優先順序判斷結局，整理成績單與課程真相。"""

from collections.abc import Callable

from . import config
from .actions import find_action
from .grades import calc_gpa, score_to_grade
from .models import Course, GameState


# 字典順序就是平手時的優先順序。
TITLES = {"study": "圖書館地縛靈", "work": "校園打工仔",
          "social": "系上社交蝴蝶", "rest": "宿舍躺平大師"}


def selected_courses(state: GameState) -> list[Course]:
    """依課表原本的順序，取出玩家已選的課。"""
    return [course for course in state.courses if course.id in state.player.course_ids]


def ending_info(ending_id: str) -> dict:
    """從設定取得結局文案；門檻只給規則使用。"""
    info = config.ENDINGS[ending_id]
    return {"id": ending_id, "name": info["name"], "description": info["description"]}


def hospital_ending(state: GameState) -> dict | None:
    """體力歸零時優先進入保健中心結局。"""
    if state.player.stamina <= config.PLAYER_LIMITS["stamina"][0]:
        return ending_info("hospital")
    return None


def burnout_ending(state: GameState) -> dict | None:
    """壓力達上限或先前已發生危機時，維持休學結局。"""
    # 行動觸發危機後，即使課程稍微減壓，也不能撤銷危機。
    if state.player.stress >= config.PLAYER_LIMITS["stress"][1] or state.crisis_reason:
        return ending_info("burnout")
    return None


def summer_school_ending(state: GameState) -> dict | None:
    """任一已選課程的總成績不及格，就先判定為暑修。"""
    if any(state.total_scores[c.id] < config.PASS_SCORE for c in selected_courses(state)
           if c.id in state.total_scores):
        return ending_info("summer_school")
    return None


def semester_gpa(state: GameState) -> float:
    """學期 GPA（只算已選課程）。"""
    return calc_gpa(state.total_scores, selected_courses(state))


def life_winner_ending(state: GameState) -> dict | None:
    """隱藏結局：GPA、心情、金錢都達標。"""
    rule = config.ENDINGS["life_winner"]
    p = state.player
    if (semester_gpa(state) >= rule["gpa_threshold"] and p.mood >= rule["mood_threshold"]
            and p.money >= rule["money_threshold"]):
        return ending_info("life_winner")
    return None


def hidden_master_ending(state: GameState) -> dict | None:
    """能力值夠高：刻意選扎實硬課的玩家。"""
    if state.player.ability >= config.ENDINGS["hidden_master"]["ability_threshold"]:
        return ending_info("hidden_master")
    return None


def lonely_honor_ending(state: GameState) -> dict | None:
    """GPA 達書卷獎門檻，但心情太低。"""
    rule = config.ENDINGS["lonely_honor"]
    if semester_gpa(state) >= rule["gpa_threshold"] and state.player.mood < rule["mood_below"]:
        return ending_info("lonely_honor")
    return None


def honor_ending(state: GameState) -> dict | None:
    """學期 GPA 達到設定門檻時，成為書卷獎候選人。"""
    if semester_gpa(state) >= config.ENDINGS["honor"]["gpa_threshold"]:
        return ending_info("honor")
    return None


def popular_ending(state: GameState) -> dict | None:
    """心情很高：社交型玩家。"""
    if state.player.mood >= config.ENDINGS["popular"]["mood_threshold"]:
        return ending_info("popular")
    return None


def rich_ending(state: GameState) -> dict | None:
    """存款很多：打工型玩家。"""
    if state.player.money >= config.ENDINGS["rich"]["money_threshold"]:
        return ending_info("rich")
    return None


def normal_ending(state: GameState) -> dict | None:
    """前面的規則都不符合時，平安度過學期。"""
    return ending_info("normal")


def action_title(state: GameState) -> str:
    """將行動轉為類別後計數，平手時依 TITLES 的順序決定。"""
    categories = []
    for action_id in state.player.action_log:
        action = find_action(action_id)
        if action is not None:
            categories.append(action["category"])
    return TITLES[max(TITLES, key=categories.count)] if categories else "開學即退場"


def report_courses(state: GameState) -> list[dict]:
    """整理已選課成績；缺少的分數留空，不把它當成零分。"""
    rows = []
    for course in selected_courses(state):
        total = state.total_scores.get(course.id)
        rows.append({"name": course.name, "credits": course.credits,
                     "coursework": state.player.coursework,
                     "midterm": state.midterm_scores.get(course.id),
                     "final": state.final_scores.get(course.id), "total": total,
                     "grade": score_to_grade(total)[0] if total is not None else "—",
                     "failed": total is not None and total < config.PASS_SCORE})
    return rows


def reveal_rating(shown: int, true: int) -> dict:
    """比較評價和真實值，回傳文字與上色用的 CSS 類別。"""
    text = f"{shown} → {true}"
    if true > shown:
        return {"text": text + " ▲", "css_class": "truth-up"}
    if true < shown:
        return {"text": text + " ▼", "css_class": "truth-down"}
    return {"text": text, "css_class": ""}


def reveal_courses(state: GameState) -> list[dict]:
    """揭曉每門已選課的甜度、涼度、扎實度。"""
    return [{"name": course.name, "assigned": course.id in state.assigned_ids,
             **{key: reveal_rating(getattr(course, "shown_" + key),
                                   getattr(course, "true_" + key))
                for key in ("sweet", "cool", "solid")}}
            for course in selected_courses(state)]


def ending_card(state: GameState, outcome: dict) -> dict:
    """組成結局頁資料；危機結局不提供成績單或 GPA。"""
    show_report = outcome["id"] not in ("hospital", "burnout")
    courses = selected_courses(state)
    earned = sum(c.credits for c in courses
                 if state.total_scores.get(c.id, -1) >= config.PASS_SCORE)
    return {**outcome, "title": action_title(state),
            "stats": {label: getattr(state.player, key) for key, label in config.STAT_LABELS.items()},
            "crisis_reason": state.crisis_reason, "show_report": show_report,
            "report_courses": report_courses(state) if show_report else [],
            "gpa": calc_gpa(state.total_scores, courses) if show_report else None,
            "earned_credits": earned if show_report else 0,
            "truth_courses": reveal_courses(state),
            "near_misses": near_misses(state, outcome["id"])}


def near_misses(state: GameState, outcome_id: str, limit: int = 2) -> list[str]:
    """列出「差一點就達成」的好結局，最接近的排前面；危機結局不提示。"""
    if outcome_id in ("hospital", "burnout"):
        return []
    p, E = state.player, config.ENDINGS
    hints: list[tuple[float, str]] = []
    if outcome_id == "summer_school":
        worst = min(state.total_scores.values(), default=config.PASS_SCORE)
        return [f"最低的一科只差 {config.PASS_SCORE - worst} 分就及格了！"]
    gpa = semester_gpa(state)
    if outcome_id == "lonely_honor":
        hints.append((0.0, f"心情只要再 {E['lonely_honor']['mood_below'] - p.mood} 點，就是真正的「書卷獎候選人」。"))
    checks = [  # (結局 id, 目前值, 門檻, 提示的最低比例, 文字)
        ("honor", gpa, E["honor"]["gpa_threshold"], 0.85, "GPA 再 {gap:.2f}"),
        ("hidden_master", p.ability, E["hidden_master"]["ability_threshold"], 0.8, "能力值再 {gap:.0f} 點"),
        ("popular", p.mood, E["popular"]["mood_threshold"], 0.8, "心情再 {gap:.0f} 點"),
        ("rich", p.money, E["rich"]["money_threshold"], 0.7, "存款再 {gap:.0f} 元"),
    ]
    for ending_id, value, goal, ratio, text in checks:
        if ending_id != outcome_id and goal * ratio <= value < goal:
            hints.append(((goal - value) / goal, text.format(gap=goal - value)
                          + f" 就是「{E[ending_id]['name']}」！"))
    winner = E["life_winner"]
    met = sum([gpa >= winner["gpa_threshold"], p.mood >= winner["mood_threshold"],
               p.money >= winner["money_threshold"]])
    if outcome_id != "life_winner" and met >= 2:
        hints.append((0.5, "好像還有一個隱藏結局……成績、心情、存款都要顧到。"))
    return [text for _, text in sorted(hints)[:limit]]


# 擴充點：結局規則依序檢查，第一個符合的就是結局。
ENDING_RULES: list[Callable[[GameState], dict | None]] = [
    hospital_ending, burnout_ending, summer_school_ending,
    life_winner_ending, hidden_master_ending, lonely_honor_ending, honor_ending,
    popular_ending, rich_ending, normal_ending,
]


def decide_ending(state: GameState) -> dict:
    """逐一詢問規則，找到第一個符合的結局，再整理頁面資料。"""
    for rule in ENDING_RULES:
        result = rule(state)
        if result is not None:
            return ending_card(state, result)
    return ending_card(state, ending_info("normal"))
