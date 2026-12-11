import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


@pytest.fixture
def client(tmp_path):
    from app import create_app
    app = create_app(str(tmp_path / "test.db"))
    return app.test_client()
