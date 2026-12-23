import pytest

from tests.helpers import build_fake_service


@pytest.fixture(autouse=True)
def no_real_configuration(monkeypatch):
    """Порожні значення не дають load_dotenv узяти справжні з .env, тож до API звернутися неможливо."""
    for name in ("GEMINI_API_KEY", "GOOGLE_API_KEY", "OBSIDIAN_VAULT"):
        monkeypatch.setenv(name, "")


@pytest.fixture
def make_service(tmp_path):
    return lambda **options: build_fake_service(tmp_path, **options)


@pytest.fixture
def service(make_service):
    return make_service()
