"""擲骰觸發後才抽選事件；資料不可用時提供備用事件。"""

from copy import deepcopy
import json
import math
from pathlib import Path
import random

from . import config
from .actions import describe_changes
from .engine import check_crisis, make_rng, next_turn
from .models import GameState, Phase, Player


FALLBACK_EVENT = {
    "id": "fallback_quiet_week",
    "title": "平靜的一週",
    "text": "這週沒什麼特別的事，校園一切如常。",
    "weeks": [],
    "choices": [{"label": "繼續努力", "effects": {"mood": 2}}],
}


def valid_numbers(values: object, nonnegative: bool = False) -> bool:
    """效果可正可負；門檻則必須是非負整數，欄位要對應玩家數值。"""
    if not isinstance(values, dict):
        return False
    return all(key in config.PLAYER_LIMITS and type(value) is int
               and (not nonnegative or value >= 0) for key, value in values.items())


def validate_outcomes(outcomes: object) -> list[str]:
    """機率結果：每個都要有標題和效果，機率是正整數且加起來剛好 100。"""
    if not isinstance(outcomes, list) or not outcomes:
        return ["機率結果必須是非空清單。"]
    errors = []
    for outcome in outcomes:
        if not isinstance(outcome, dict):
            return ["機率結果必須是字典。"]
        if not isinstance(outcome.get("title"), str) or not outcome["title"].strip():
            errors.append("機率結果缺少標題。")
        if not isinstance(outcome.get("text", ""), str):
            errors.append("機率結果的說明必須是文字。")
        if type(outcome.get("chance")) is not int or outcome["chance"] <= 0:
            errors.append("機率結果的 chance 必須是正整數（百分比）。")
        if not valid_numbers(outcome.get("effects")):
            errors.append("機率結果的效果格式錯誤。")
    if not errors and sum(o["chance"] for o in outcomes) != 100:
        errors.append("機率結果的 chance 加起來必須是 100。")
    return errors


def validate_choice(choice: object) -> list[str]:
    """檢查單一選項的文字、效果（固定 effects 或機率 outcomes 二選一）與門檻。"""
    if not isinstance(choice, dict):
        return ["選項必須是字典。"]
    errors = []
    if not isinstance(choice.get("label"), str) or not choice["label"].strip():
        errors.append("選項缺少名稱。")
    if ("effects" in choice) == ("outcomes" in choice):
        errors.append("選項必須有 effects 或 outcomes 其中一個。")
    elif "outcomes" in choice:
        errors.extend(validate_outcomes(choice["outcomes"]))
    elif not valid_numbers(choice.get("effects")):
        errors.append("選項效果格式錯誤。")
    if not valid_numbers(choice.get("require", {}), nonnegative=True):
        errors.append("選項門檻格式錯誤。")
    return errors


def valid_weight(weight: object) -> bool:
    """權重必須能用於抽籤；過大的整數也視為格式錯誤。"""
    if type(weight) not in (int, float) or weight <= 0:
        return False
    try:
        return math.isfinite(weight)
    except OverflowError:
        return False


def validate_event(event: dict) -> list[str]:
    """回傳錯誤清單；空清單表示這筆事件可以使用。"""
    if not isinstance(event, dict):
        return ["事件必須是字典。"]
    errors = []
    for key in ("id", "title", "text"):
        if not isinstance(event.get(key), str) or not event[key].strip():
            errors.append(f"事件缺少 {key} 文字。")
    weeks = event.get("weeks")
    if not isinstance(weeks, list) or not all(type(w) is int and w > 0 for w in weeks):
        errors.append("事件週次必須是正整數清單。")
    weight = event.get("weight", 1)
    if not valid_weight(weight):
        errors.append("事件權重必須是大於零的有限數字。")
    if not isinstance(event.get("special", False), bool):
        errors.append("special 必須是 true 或 false。")  # v2.8：true 的事件用假視窗顯示
    choices = event.get("choices")
    if not isinstance(choices, list) or not 1 <= len(choices) <= config.MAX_EVENT_CHOICES:
        errors.append(f"事件必須有 1～{config.MAX_EVENT_CHOICES} 個選項。")
    else:
        for choice in choices:
            errors.extend(validate_choice(choice))
    return errors


def load_events(path: str | Path) -> list[dict]:
    """讀取有效事件；錯誤時回傳空清單，讓抽選函式接手使用備用事件。"""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        print("警告：事件檔案無法讀取，改用備用事件。")
        return []
    if not isinstance(data, list):
        print("警告：事件資料最外層必須是清單，改用備用事件。")
        return []
    events, seen = [], set()
    for event in data:
        errors = validate_event(event)
        if errors or event["id"] in seen:
            print("警告：略過格式錯誤或代號重複的事件。")
            continue
        events.append(event)
        seen.add(event["id"])
    return events


def pick_event(events: list[dict], week: int, rng: random.Random) -> dict:
    """只從本週可出現的事件依權重抽選，沒有候選時使用備用事件。"""
    # 擴充點：事件指定只在平日或週末出現，留待之後加入。
    available = [event for event in events if week in event["weeks"]]
    if not available:
        return deepcopy(FALLBACK_EVENT)
    weights = [event.get("weight", 1) for event in available]
    # 同除以最大權重，避免很多很大的權重相加時超出浮點數範圍。
    largest = max(weights)
    return deepcopy(rng.choices(available, weights=[w / largest for w in weights], k=1)[0])


def check_require(player: Player, require: dict[str, int]) -> list[str]:
    """列出沒有達到的門檻，數值剛好相等就可以選擇。"""
    return [f"{config.STAT_LABELS[key]}未達 {minimum}"
            for key, minimum in require.items() if getattr(player, key) < minimum]


def current_event(state: GameState) -> dict:
    """記住本週事件代號；重整不重抽，事件檔消失時安全改用備用事件。"""
    if state.current_event_id == FALLBACK_EVENT["id"]:
        return deepcopy(FALLBACK_EVENT)
    loaded = load_events(config.EVENTS_PATH)
    if state.current_event_id is None:
        event = pick_event(loaded, state.week, make_rng(state.seed, "event", state.week, state.turn))
    else:
        event = next((item for item in loaded if item["id"] == state.current_event_id),
                     deepcopy(FALLBACK_EVENT))
    state.current_event_id = event["id"]
    return event


def pick_outcome(outcomes: list[dict], rng: random.Random) -> dict:
    """依 chance（百分比）抽一個結果；同一局同一事件重整也會抽到同一個。"""
    roll = rng.randint(1, 100)
    total = 0
    for outcome in outcomes:
        total += outcome["chance"]
        if roll <= total:
            return outcome
    return outcomes[-1]


def resolve_choice(state: GameState, choice_index: int) -> None:
    """驗證選項後套用效果；危機就停止，否則接續下一回合或每週結算。"""
    if state.phase != Phase.WEEK_EVENT:
        state.last_message = "目前不是選擇事件回應的階段。"
        return
    event = current_event(state)
    if type(choice_index) is not int or not 0 <= choice_index < len(event["choices"]):
        state.last_message = "沒有這個事件選項，請重新選擇。"
        return
    choice = event["choices"][choice_index]
    errors = check_require(state.player, choice.get("require", {}))
    if errors:
        state.last_message = "、".join(errors)
        return
    result_text = ""
    effects = choice.get("effects", {})
    if "outcomes" in choice:
        rng = make_rng(state.seed, "outcome", state.week, state.turn, event["id"], choice_index)
        outcome = pick_outcome(choice["outcomes"], rng)
        effects = outcome["effects"]
        result_text = f"【{outcome['title']}】{outcome.get('text', '')}"
    before = state.player.to_dict()
    state.player.apply_effects(effects)
    if check_crisis(state):
        return
    state.last_message = (f"{event['title']}：{choice['label']}。{result_text}"
                          + describe_changes(before, state.player))
    next_turn(state)
