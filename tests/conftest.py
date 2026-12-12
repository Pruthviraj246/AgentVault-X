import pytest
from fastapi.testclient import TestClient

from agentvault.config import Settings
from agentvault.main import create_app


@pytest.fixture
def settings(tmp_path):
    return Settings(
        _env_file=None,
        llm_mode="offline_test",
        database_url="sqlite:///" + str(tmp_path / "test.db"),
        agentvault_admin_token="local-test-auth",
        groq_api_key="",
        openrouter_api_key="",
        max_output_tokens=1024,
    )


@pytest.fixture
def client(settings):
    with TestClient(
        create_app(settings), headers={"Authorization": "Bearer local-test-auth"}
    ) as c:
        yield c
