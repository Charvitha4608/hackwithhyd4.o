"""Fixtures for the API tests: a fresh Runtime per test (tmp state / notebook / metrics dirs) and
a TestClient that runs the FastAPI lifespan (Telegram polling on FakeTelegram).

Import the fixtures into a test module:  ``from tests.conftest_runtime import api, client, rt``.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.data import clear_caches
from app.health import HEALTH
from app.main import app
from app.runtime import Runtime, drop_runtime, reset_runtime
from tests.api_helpers import Api


@pytest.fixture
def state_dir(tmp_path: Path) -> Path:
    d = tmp_path / "state"
    d.mkdir()
    return d


@pytest.fixture
def rt(tmp_path: Path, state_dir: Path) -> Iterator[Runtime]:
    """A fresh runtime per test: SAHAY_FAKE_ALL=1 (tests/conftest.py) -> every service is a fake."""
    clear_caches()
    HEALTH.reset()
    runtime = reset_runtime(state_dir=state_dir, notebook_dir=tmp_path / "notebook",
                            metrics_dir=tmp_path / "metrics")
    yield runtime
    drop_runtime()
    HEALTH.reset()


@pytest.fixture
def client(rt: Runtime) -> Iterator[TestClient]:
    with TestClient(app) as c:
        yield c


@pytest.fixture
def api(client: TestClient, rt: Runtime) -> Api:
    return Api(client=client, rt=rt)
