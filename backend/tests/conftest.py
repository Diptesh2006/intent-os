import io

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.config import Settings
from app.main import create_app


def make_settings(tmp_path, **overrides) -> Settings:
    values = dict(database_url='sqlite://', upload_dir=str(tmp_path / 'uploads'), nrouter_api_key=None,
                  demo_mode=True, seed_on_startup=True, _env_file=None)
    values.update(overrides)
    return Settings(**values)


@pytest.fixture
def settings(tmp_path):
    return make_settings(tmp_path)


@pytest.fixture
def client(settings):
    with TestClient(create_app(settings)) as c:
        c.post('/api/demo/reset')
        yield c


@pytest.fixture
def png_bytes():
    out = io.BytesIO()
    Image.new('RGB', (40, 30), (200, 180, 40)).save(out, format='PNG')
    return out.getvalue()
