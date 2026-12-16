"""驗證線上部署設定（健康檢查、環境變數金鑰與 Cookie 安全性）。"""

import os
from pathlib import Path
import subprocess
import sys

from app import app


PROJECT_DIR = Path(__file__).resolve().parents[1]


def test_healthz_returns_ok_without_setting_session():
    app.config.update(TESTING=True)
    client = app.test_client()
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.get_data(as_text=True) == "ok"
    assert "Set-Cookie" not in response.headers


def test_cookie_security_defaults_and_env_overrides():
    assert app.config["SESSION_COOKIE_HTTPONLY"] is True
    assert app.config["SESSION_COOKIE_SAMESITE"] == "Lax"

    env = dict(os.environ, SECRET_KEY="prod-test-key", SESSION_COOKIE_SECURE="1")
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "from app import app; "
                "assert app.config['SECRET_KEY'] == 'prod-test-key'; "
                "assert app.config['SESSION_COOKIE_SECURE'] is True"
            ),
        ],
        cwd=PROJECT_DIR,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
