"""數值變化的紅綠標示。"""

from game.ui import colorize_message


def test_good_and_bad_changes_get_colors():
    html = str(colorize_message("你選擇讀書：平時表現 +6、體力 -5、壓力 +6、金錢 +300"))
    assert '<span class="delta up">平時表現 +6</span>' in html
    assert '<span class="delta down">體力 -5</span>' in html
    assert '<span class="delta down">壓力 +6</span>' in html  # 壓力上升是壞事
    assert '<span class="delta up">金錢 +300</span>' in html


def test_stress_going_down_is_good():
    assert '<span class="delta up">壓力 -8</span>' in str(colorize_message("壓力 -8"))


def test_html_is_escaped_and_plain_text_unchanged():
    html = str(colorize_message("<b>加簽成功</b>"))
    assert "<b>" not in html and "&lt;b&gt;" in html
    assert str(colorize_message("")) == ""


# ---- v2.7 狀態列：金錢、能力值的數字框 ----
from game.models import Player
from game.ui import bar_values, number_view


def test_number_view_shows_money_and_ability_changes():
    before = bar_values(Player(money=1500, ability=10))
    numbers = number_view(Player(money=1200, ability=11), before)
    money, ability = numbers
    assert (money["label"], money["value"], money["delta"], money["good"]) == ("金錢", 1200, -300, False)
    assert (ability["label"], ability["delta"], ability["good"]) == ("能力值", 1, True)


def test_number_view_without_history_has_no_change():
    assert [n["delta"] for n in number_view(Player(), None)] == [0, 0]


def test_dashboard_page_shows_number_boxes_with_change():
    from app import app
    from game.engine import new_game
    from game.models import Phase
    state = new_game()
    state.phase = Phase.WEEK_ACTION
    client = app.test_client()
    with client.session_transaction() as saved:
        saved["state"] = state.to_dict()
        saved["shown_bars"] = {**bar_values(state.player), "money": state.player.money - 300}
    page = client.get("/").get_data(as_text=True)
    assert 'class="number-stat row-1"' in page and 'class="number-stat row-2"' in page
    assert '<small class="delta up">+300</small>' in page
    page_again = client.get("/").get_data(as_text=True)  # 重新整理後變化消失
    assert '<small class="delta up">+300</small>' not in page_again
