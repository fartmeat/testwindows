"""中途重新開始按鈕（v2.6）。"""

from app import app
from game.engine import new_game
from game.models import Phase


def page_for(phase):
    state = new_game()
    state.phase = phase
    client = app.test_client()
    with client.session_transaction() as saved:
        saved["state"] = state.to_dict()
    return client, client.get("/").get_data(as_text=True)


def test_restart_button_shows_during_the_semester():
    _, page = page_for(Phase.WEEK_ACTION)
    assert "重新開始" in page and "確定放棄這學期？" in page
    assert 'action="/reset"' in page


def test_start_and_ending_pages_do_not_show_it():
    _, start = page_for(Phase.START)
    assert "確定放棄這學期？" not in start


def test_reset_clears_the_game():
    client, _ = page_for(Phase.WEEK_ACTION)
    assert client.post("/reset").status_code == 302
    with client.session_transaction() as saved:
        assert "state" not in saved
