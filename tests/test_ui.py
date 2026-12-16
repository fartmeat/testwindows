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
