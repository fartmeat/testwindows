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
    "money": "金錢", "ability": "能力值", "study_hours": "讀書時數",
}

DEMO_LAST_WEEK = 4
REGISTRATION_WEEK = 1
FIRST_ACTION_WEEK = 2

START_POINTS = 100
MIN_CREDITS = 12
MAX_CREDITS = 20
BASE_COST = 5
SWEET_WEIGHT = 3
COOL_WEIGHT = 2
REVIEW_ERROR = 2  # 評價誤差範圍：-2 ～ +2。
MIN_RATING = 1
MAX_RATING = 9

INITIAL_STAMINA = 80
INITIAL_STRESS = 20
INITIAL_MOOD = 60
INITIAL_MONEY = 3000
INITIAL_ABILITY = 0
INITIAL_STUDY_HOURS = 0

# 每組數字是（最低值，最高值）；None 表示沒有上限。
PLAYER_LIMITS = {
    "stamina": (0, 100),
    "stress": (0, 100),
    "mood": (0, 100),
    "money": (0, None),
    "ability": (0, None),
    "study_hours": (0, None),
}

# 擴充點：新增日常行動時，在這個字典加入名稱與效果。
ACTIONS = {
    "study": {
        "label": "認真讀書",
        "effects": {
            "study_hours": 10, "stress": 8, "stamina": -10,
            "mood": -5, "ability": 2,
        },
    },
    "work": {
        "label": "校內打工",
        "effects": {"money": 600, "stress": 5, "stamina": -12, "mood": -3},
    },
    "social": {
        "label": "社交娛樂",
        "effects": {"money": -400, "stress": -8, "stamina": -5, "mood": 15},
    },
    "rest": {
        "label": "睡覺休息",
        "effects": {"stamina": 20, "stress": -10, "mood": 5},
    },
}

SECRET_KEY = os.environ.get("SECRET_KEY") or "campus-sim-demo-only"  # 正式上線請設定 SECRET_KEY 環境變數。
