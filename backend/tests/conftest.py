import pymupdf
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.core.db import get_db
from app.core.storage import reset_storage
from app.main import app
from app.models import Base


def make_pdf(text: str = "NET QUANTITY 250 g") -> bytes:
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((72, 72), text, fontsize=12)
    data = doc.tobytes()
    doc.close()
    return data


@pytest.fixture(autouse=True)
def _disable_llm(monkeypatch):
    """Tests must never call a real model: no keys, no network, no cost."""
    monkeypatch.setattr(settings, "llm_api_key", None)
    monkeypatch.setattr(settings, "llm_base_url", None)


@pytest.fixture()
def session_factory(tmp_path):
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    yield factory
    engine.dispose()


@pytest.fixture()
def client(tmp_path, session_factory, monkeypatch):
    settings.storage_backend = "local"
    settings.local_storage_root = tmp_path / "storage"
    reset_storage()

    import app.core.db as db_module

    monkeypatch.setattr(db_module, "SessionLocal", session_factory)

    def override_db():
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    reset_storage()


@pytest.fixture()
def pdf_bytes() -> bytes:
    return make_pdf()
