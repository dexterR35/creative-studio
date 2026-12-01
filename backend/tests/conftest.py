import os
import sys
import tempfile
from pathlib import Path
import pytest

test_storage = tempfile.TemporaryDirectory(prefix='aics-tests-')
os.environ['AICS_DATA_DIR'] = test_storage.name
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

@pytest.fixture(autouse=True)
def isolate_submission_windows():
    # Independent test scenarios must not share a browser's rolling rate window.
    yield
    main = sys.modules.get('app.main')
    if main:
        with main.submissions.lock:
            main.submissions.recent.clear()
            main.submissions.rates.clear()

@pytest.fixture(scope='session')
def client():
    from fastapi.testclient import TestClient
    from app.main import app
    with TestClient(app) as client:
        yield client
    from app.main import store
    store.engine.dispose()


@pytest.fixture(autouse=True)
def isolate_comfy_server(monkeypatch):
    from app.comfy_client import comfy
    monkeypatch.setattr(comfy, 'information', lambda **kwargs: {})
    monkeypatch.setattr(comfy, 'request', lambda *args, **kwargs: pytest.fail('Unit tests must mock the shared ComfyUI transport'))
