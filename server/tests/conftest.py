import os
import tempfile

os.environ["DATA_DIR"] = tempfile.mkdtemp()
os.environ.pop("SARVAM_API_KEY", None)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


@pytest.fixture
def client():
    c = TestClient(app)
    c.post("/api/admin/reset")
    return c
