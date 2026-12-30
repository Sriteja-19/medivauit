import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.config import Settings
from app.main import create_app


@pytest.mark.parametrize(
    "overrides",
    [
        {"frontend_origin": "*"},
        {"frontend_origin": "http://localhost:3000/path"},
        {"backend_port": 65536},
        {"app_env": "production", "debug": True},
        {"backend_host": "0.0.0.0"},
        {"api_v1_prefix": "bad"},
    ],
)
def test_invalid(overrides):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, **overrides)


def test_production():
    config = Settings(_env_file=None, app_env="production", debug=False)
    with TestClient(create_app(config)) as client:
        for path in ("/docs", "/redoc", "/openapi.json"):
            assert client.get(path).status_code == 404


def test_environment(monkeypatch):
    monkeypatch.setenv("BACKEND_PORT", "8111")
    monkeypatch.setenv("API_V1_PREFIX", "/custom/v1")
    monkeypatch.setenv("APP_VERSION", "0.2.0")
    config = Settings(_env_file=None)
    assert config.backend_port == 8111
    with TestClient(create_app(config)) as client:
        assert client.get("/custom/v1/health").json()["version"] == "0.2.0"
