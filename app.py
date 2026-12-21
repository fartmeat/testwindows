"""路由只接收表單、呼叫引擎、保存 session 並顯示或轉址。"""

import os

from flask import Flask, redirect, render_template, request, session
from werkzeug.middleware.proxy_fix import ProxyFix

from game import config, engine, events
from game.models import GameState, Phase
from game.ui import bar_values, bar_view, colorize_message, number_view


app = Flask(__name__)
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)
# 讓模板可以用 {{ 文字|colorize }} 把數值變化標成紅綠色。
app.jinja_env.filters["colorize"] = colorize_message
app.config["SECRET_KEY"] = config.SECRET_KEY
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
if os.environ.get("SESSION_COOKIE_SECURE", "").lower() in ("1", "true", "yes"):
    app.config["SESSION_COOKIE_SECURE"] = True
if (
    "gunicorn" in os.environ.get("SERVER_SOFTWARE", "")
    and config.SECRET_KEY == "campus-sim-demo-only"
):
    app.logger.warning("目前使用預設開發 SECRET_KEY，正式上線請設定 SECRET_KEY 環境變數。")


def load_state() -> GameState:
    """還原狀態；舊版存檔不相容時，回到開始畫面而不是顯示錯誤。"""
    try:
        return GameState.from_dict(session["state"]) if "state" in session else GameState()
    except (TypeError, KeyError, ValueError):
        return GameState(last_message="遊戲資料格式已更新，請重新開始新學期。")


def save_and_redirect(state: GameState):
    """每個表單送出後都轉址，避免重整頁面時再執行同一筆表單。"""
    session["state"] = state.to_dict()
    return redirect("/")


def show_unimplemented(function_name: str):
    """使用不會執行 TODO 的開始模板，保留原本狀態並顯示提示。"""
    template, context = engine.get_view(GameState())
    state = load_state()
    state.last_message = f"這個功能還沒實作：{function_name}"
    context["state"] = state
    context["bars"] = bar_view(state.player, None)
    context["numbers"] = number_view(state.player, None)
    return render_template(template, **context)


@app.errorhandler(NotImplementedError)
def handle_unimplemented(error: NotImplementedError):
    """從錯誤發生的位置取出函式名；表單仍先轉址，避免重複送出。"""
    trace = error.__traceback__
    while trace is not None and trace.tb_next is not None:
        trace = trace.tb_next
    name = trace.tb_frame.f_code.co_name if trace is not None else "未知函式"
    if request.method == "POST":
        session["unfinished_function"] = name
        return redirect("/")
    return show_unimplemented(name)


@app.get("/")
def index():
    """顯示引擎指定的模板，也保存本週固定的事件代號。"""
    unfinished = session.pop("unfinished_function", None)
    if unfinished is not None:
        return show_unimplemented(unfinished)
    state = load_state()
    template, context = engine.get_view(state)
    # 跟上一頁顯示的數值比較，讓進度條從舊長度動到新長度；重新整理不會再動一次。
    context["bars"] = bar_view(state.player, session.get("shown_bars"))
    context["numbers"] = number_view(state.player, session.get("shown_bars"))
    context["event_result"] = session.pop("event_result", False)  # 只顯示一次，重新整理就消失
    session["shown_bars"] = bar_values(state.player)
    session["state"] = state.to_dict()
    return render_template(template, **context)


@app.post("/new")
def new():
    """請引擎開一局新的遊戲。"""
    session.pop("shown_bars", None)  # 新局不要從上一局的數值開始動
    return save_and_redirect(engine.new_game())


@app.post("/register")
def register():
    """接收課程清單與試算或送出模式。"""
    state = load_state()
    engine.register_courses(state, request.form.getlist("course_ids"),
                            request.form.get("mode", "preview"))
    return save_and_redirect(state)


@app.post("/action")
def action():
    """接收本週行動。"""
    state = load_state()
    engine.perform_action(state, request.form.get("action_id", ""))
    return save_and_redirect(state)


@app.post("/event")
def event():
    """接收事件選項編號。"""
    state = load_state()
    special = state.phase == Phase.WEEK_EVENT and events.current_event(state).get("special", False)
    engine.choose_event(state, request.form.get("choice_index", ""))
    # 突發事件選完後，下一頁用假視窗顯示結果（遊戲結束或選項無效時不顯示）
    if special and state.phase not in (Phase.WEEK_EVENT, Phase.ENDING):
        session["event_result"] = True
    return save_and_redirect(state)


@app.get("/healthz")
def healthz():
    """供雲端平台健康檢查使用，避免每次探測都寫入 session。"""
    return "ok", 200


@app.post("/reset")
def reset():
    """清除 session，回到開始畫面。"""
    session.clear()
    return redirect("/")


@app.post("/continue")
def continue_exam():
    """接收考試週的繼續按鈕，由引擎決定下一階段。"""
    state = load_state()
    engine.continue_after_exam(state)
    return save_and_redirect(state)


@app.post("/lottery/continue")
def continue_lottery():
    """請引擎從抽籤結果前往第 2 週。"""
    state = load_state()
    engine.continue_after_lottery(state)
    return save_and_redirect(state)


@app.post("/add-drop/event")
def add_drop_event():
    """接收加簽事件選項，規則交由引擎處理。"""
    state = load_state()
    engine.choose_add_drop_event(state, request.form.get("choice_index", ""))
    return save_and_redirect(state)


@app.post("/add-drop/apply")
def add_drop_apply():
    """接收單門課的加簽申請。"""
    state = load_state()
    engine.apply_add_course(state, request.form.get("course_id", ""))
    return save_and_redirect(state)


@app.post("/add-drop/finish")
def add_drop_finish():
    """請引擎完成遞補並進入第 2 週週末。"""
    state = load_state()
    engine.finish_add_drop(state)
    return save_and_redirect(state)
