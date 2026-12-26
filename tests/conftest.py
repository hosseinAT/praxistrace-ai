from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from praxistrace.api import create_app
from praxistrace.config import Config
from praxistrace.rag.retrieve import Search


@pytest.fixture(scope="session")
def index():
    return Search(Config())


@pytest.fixture
def cfg(tmp_path: Path):
    return Config(db=tmp_path / "test.sqlite3")


@pytest.fixture
def client(cfg):
    with TestClient(create_app(cfg)) as client:
        yield client
