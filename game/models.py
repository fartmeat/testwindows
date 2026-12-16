"""用資料類別保存一局遊戲，並轉成可以放進 session 的字典。"""

from dataclasses import asdict, dataclass, field
from enum import Enum

from . import config


class Phase(Enum):
    """列出日常與考試階段，避免到處手寫字串。"""

    START = "START"
    REGISTRATION = "REGISTRATION"
    LOTTERY_RESULT = "LOTTERY_RESULT"
    ADD_DROP = "ADD_DROP"
    WEEK_ACTION = "WEEK_ACTION"
    WEEK_EVENT = "WEEK_EVENT"
    MIDTERM = "MIDTERM"
    FINAL = "FINAL"
    ENDING = "ENDING"


@dataclass
class Course:
    """真實屬性供規則計算；結局前的畫面只使用 shown 開頭的評價值。"""

    id: str
    name: str
    category: str
    credits: int
    true_sweet: int
    true_cool: int
    true_solid: int
    shown_sweet: int
    shown_cool: int
    shown_solid: int

    def to_dict(self) -> dict:
        """將課程欄位轉成字典。"""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "Course":
        """還原含評價值的課程；原始 JSON 的評價要由選課模組產生。"""
        return cls(**data)

    # 擴充點：新增課程屬性時，同步調整結局的真相揭曉欄位。


@dataclass
class Player:
    """保存六項數值、已選課程與每週行動紀錄。"""

    stamina: int = config.INITIAL_STAMINA
    stress: int = config.INITIAL_STRESS
    mood: int = config.INITIAL_MOOD
    money: int = config.INITIAL_MONEY
    ability: int = config.INITIAL_ABILITY
    coursework: int = config.INITIAL_COURSEWORK
    # default_factory 讓每位玩家擁有自己的清單，不會共用同一份。
    course_ids: list[str] = field(default_factory=list)
    action_log: list[str] = field(default_factory=list)

    def apply_effects(self, effects: dict[str, int]) -> None:
        """加上效果並限制數值；呼叫端之後必須檢查危機。"""
        for name, change in effects.items():
            minimum, maximum = config.PLAYER_LIMITS[name]
            value = max(minimum, getattr(self, name) + change)
            if maximum is not None:
                value = min(maximum, value)
            setattr(self, name, value)

    def to_dict(self) -> dict:
        """轉成獨立的字典，修改字典不會改到原本的清單。"""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "Player":
        """從字典還原玩家，並複製兩份清單以免共用資料。"""
        values = dict(data)
        values["course_ids"] = list(data.get("course_ids", []))
        values["action_log"] = list(data.get("action_log", []))
        return cls(**values)


@dataclass
class GameState:
    """保存整局狀態；START 用第 0 週表示遊戲尚未開始。"""

    phase: Phase = Phase.START
    week: int = 0
    seed: int = 0  # 開新局時由呼叫端提供種子；0 也可用於固定測試。
    player: Player = field(default_factory=Player)
    courses: list[Course] = field(default_factory=list)
    current_event_id: str | None = None
    turn: int = 0
    events_this_week: int = 0
    selected_ids: list[str] = field(default_factory=list)
    lottery_results: dict[str, bool] = field(default_factory=dict)
    add_bonus: float = 0.0
    add_event_done: bool = False
    add_attempted: list[str] = field(default_factory=list)
    assigned_ids: list[str] = field(default_factory=list)
    last_message: str = ""
    crisis_reason: str | None = None
    # 擴充點：之後可將剩餘點數部分轉存，Demo 只記錄數字。
    leftover_points: int = config.START_POINTS
    midterm_scores: dict[str, int] = field(default_factory=dict)
    final_scores: dict[str, int] = field(default_factory=dict)
    total_scores: dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> dict:
        """列舉要轉成字串，巢狀資料也要轉成普通字典。"""
        data = asdict(self)
        data["phase"] = self.phase.value
        return data

    @classmethod
    def from_dict(cls, data: dict) -> "GameState":
        """把 session 字典還原成列舉、玩家及課程物件。"""
        values = dict(data)
        values["phase"] = Phase(data["phase"])
        values["player"] = Player.from_dict(data["player"])
        values["courses"] = [Course.from_dict(item) for item in data["courses"]]
        for name in ("selected_ids", "add_attempted", "assigned_ids"):
            values[name] = list(data.get(name, []))
        for name in ("midterm_scores", "final_scores", "total_scores", "lottery_results"):
            values[name] = dict(data.get(name, {}))
        return cls(**values)
