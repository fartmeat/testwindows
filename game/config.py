"""集中放可調整的數字，組員改規則時可以先看這裡。"""

import os
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
COURSES_PATH = DATA_DIR / "courses.json"
EVENTS_PATH = DATA_DIR / "events.json"
SEED_BITS = 63
COURSE_STRESS_BASE = 5
COURSE_STRESS_WEIGHT = 0.5
COURSE_ABILITY_DIVISOR = 20
STRESS_WARNING = 70
MAX_EVENT_CHOICES = 3
STAT_LABELS = {
    "stamina": "體力", "stress": "壓力", "mood": "心情",
    "money": "金錢", "ability": "能力值", "coursework": "平時表現",
}

LAST_WEEK = 16
MIDTERM_WEEK = 8
FINAL_WEEK = 16
EXAM_STRESS = 10
COURSEWORK_DECAY = 5  # 12/15：4→5，抵銷事件帶來的平時表現
# 12/15：每週生活費。錢不夠時付掉剩下的錢，並套用 BROKE_EFFECTS（吃泡麵度日）。
LIVING_COST = 200
BROKE_EFFECTS = {"stamina": -6, "mood": -8}
EXAM_BASE = 50
EXAM_COURSEWORK_WEIGHT = 0.25
EXAM_SWEET_WEIGHT = 3
EXAM_RANDOM = 5
GRADE_WEIGHTS = {"coursework": 0.3, "midterm": 0.3, "final": 0.4}

# 政大成績百分等第轉換標準（106 學年度起適用）
GRADE_TABLE = [
    (90, "A+", 4.3), (85, "A", 4.0), (80, "A-", 3.7),
    (77, "B+", 3.3), (73, "B", 3.0), (70, "B-", 2.7),
    (67, "C+", 2.3), (63, "C", 2.0), (60, "C-", 1.7),
    (50, "D", 1.0), (1, "E", 0.0), (0, "X", 0.0),
]
PASS_SCORE = 60
# 結局文案與門檻。判定順序在 ending.ENDING_RULES；12/15 新增四個「沒被當才能達成」的好結局。
ENDINGS = {
    "hospital": {"name": "保健中心常客", "description": "體力透支被送進醫院，這學期只能辦休學了。"},
    "burnout": {"name": "壓力爆表", "description": "你決定先休學一學期，好好照顧自己。"},
    "summer_school": {"name": "暑修預定", "description": "有科目沒過，這個暑假要在學校度過了。"},
    "life_winner": {"name": "人生勝利組", "description": "成績好、朋友多、口袋也不空。學長姐都在問你是怎麼辦到的。",
                    "gpa_threshold": 3.0, "mood_threshold": 60, "money_threshold": 2000, "hidden": True},
    "hidden_master": {"name": "隱藏大神", "description": "你修的都是最硬的課，同學開始偷偷叫你「大神」。",
                      "ability_threshold": 80},
    "lonely_honor": {"name": "卷到沒朋友", "description": "成績單很漂亮，但這學期好像沒跟任何人好好吃過一頓飯。",
                     "gpa_threshold": 3.7, "mood_below": 30},
    "honor": {"name": "書卷獎候選人", "description": "成績亮眼，系辦公告欄上可能會出現你的名字。",
              "gpa_threshold": 3.7},
    "popular": {"name": "系上風雲人物", "description": "走在校園裡到處都有人跟你打招呼，你是大家最想約的人。",
                "mood_threshold": 80},
    "rich": {"name": "小小富翁", "description": "這學期打工存下一筆錢，寒假的旅行基金有著落了。",
             "money_threshold": 5000},
    "normal": {"name": "平安度過", "description": "不算完美，但你撐過了這 16 週。"},
}
MIN_SCORE = 0
MAX_SCORE = 100
REGISTRATION_WEEK = 1
FIRST_ACTION_WEEK = 2

START_POINTS = 100
MIN_CREDITS = 12
MAX_CREDITS = 20
BASE_COST = 5
SWEET_WEIGHT = 3
COOL_WEIGHT = 2
REVIEW_ERROR = 2  # 評價誤差範圍：-2 ～ +2。
POPULARITY_CENTER = 10
LOTTERY_POPULARITY_WEIGHT = 0.04
LOTTERY_MIN_CHANCE = 0.15
LOTTERY_MAX_CHANCE = 0.95
ADD_BASE_CHANCE = 0.6
ADD_POPULARITY_WEIGHT = 0.03
ADD_FAIL_EFFECTS = {"mood": -5}
ADD_DROP_EVENT = {
    "title": "加退選週開始了",
    "text": "想上的課沒選到，教授說名額有限，加簽要看誠意。你打算怎麼做？",
    "choices": [
        {"label": "一早去辦公室堵教授", "effects": {"stamina": -8}, "add_bonus": 0.2},
        {"label": "寫一封誠懇的加簽信", "effects": {"mood": -3}, "add_bonus": 0.1},
        {"label": "隨緣就好", "effects": {}, "add_bonus": 0.0},
    ],
}
MIN_RATING = 1
MAX_RATING = 9

INITIAL_STAMINA = 80
INITIAL_STRESS = 20
INITIAL_MOOD = 60
INITIAL_MONEY = 3000
INITIAL_ABILITY = 0
INITIAL_COURSEWORK = 60

# 每組數字是（最低值，最高值）；None 表示沒有上限。
PLAYER_LIMITS = {
    "stamina": (0, 100),
    "stress": (0, 100),
    "mood": (0, 100),
    "money": (0, None),
    "ability": (0, None),
    "coursework": (0, 100),
}

# 擴充點：想改成一週 3 回合，只要在清單加一項。
TURNS = [
    {
        "id": "weekday", "label": "平日", "event_chance": 0.4,
        "actions": {
            "attend": {"label": "認真上課", "category": "study",
                       "effects": {"coursework": 4, "stamina": -6, "stress": 3, "mood": -2}},
            "skip": {"label": "翹課補眠", "category": "rest",
                     "effects": {"coursework": -3, "stamina": 10, "stress": -5, "mood": 2}},
            "parttime": {"label": "課後打工", "category": "work",
                         "effects": {"money": 300, "coursework": 3, "stamina": -7, "stress": 3}},  # 12/15 平衡：2→3
        },
    },
    {
        "id": "weekend", "label": "週末", "event_chance": 0.5,
        "actions": {
            "study": {"label": "讀書", "category": "study",
                      "effects": {"coursework": 6, "stamina": -5, "stress": 6, "mood": -3, "ability": 1}},
            "work": {"label": "打工", "category": "work",
                     "effects": {"money": 400, "stamina": -8, "stress": 3, "mood": -2}},
            "play": {"label": "出去玩", "category": "social",
                     "effects": {"money": -300, "mood": 10, "stress": -8, "stamina": -4}},
            "sleep": {"label": "睡一整天", "category": "rest",
                      "effects": {"stamina": 12, "stress": -6, "mood": 2}},
        },
    },
]
MAX_EVENTS_PER_WEEK = 1

# 正式上線時在 Render 設定環境變數 SECRET_KEY；本機沒設定就用預設值。
SECRET_KEY = os.environ.get("SECRET_KEY") or "campus-sim-demo-only"
