import pytest
from app.config import Settings
from pydantic import ValidationError


def test_secret_key_is_required(monkeypatch):
    monkeypatch.delenv("STOCKPILOT_SECRET_KEY", raising=False)
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


@pytest.mark.parametrize("value", ["too-short", "dev-secret-change-me-in-prod-32b+"])
def test_weak_or_placeholder_secret_is_rejected(monkeypatch, value):
    monkeypatch.setenv("STOCKPILOT_SECRET_KEY", value)
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_strong_secret_is_accepted(monkeypatch):
    monkeypatch.setenv("STOCKPILOT_SECRET_KEY", "x" * 40)
    assert Settings(_env_file=None).secret_key == "x" * 40


def test_demo_password_is_read_from_env_file(monkeypatch, tmp_path):
    monkeypatch.delenv("STOCKPILOT_DEMO_PASSWORD", raising=False)
    env_file = tmp_path / ".env"
    env_file.write_text("STOCKPILOT_SECRET_KEY=xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx\nSTOCKPILOT_DEMO_PASSWORD=from-env-file\n")
    assert Settings(_env_file=env_file).demo_password == "from-env-file"
