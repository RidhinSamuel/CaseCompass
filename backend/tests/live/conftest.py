"""Live tests spend real provider calls, so they also need an explicit `-m live`.

GEMINI_API_KEY alone is not enough: a developer or CI shell that has the key exported would
otherwise run them (and use quota) on every plain `pytest`.
"""
import uuid

import pytest
from sqlalchemy import text


def pytest_collection_modifyitems(config, items):
    if "live" in (config.getoption("-m") or ""):
        return
    skip = pytest.mark.skip(reason="Live test: run with `pytest -m live` and GEMINI_API_KEY set.")
    for item in items:
        if "live" in item.keywords:
            item.add_marker(skip)


@pytest.fixture()
def db():
    from app.db.session import SessionLocal

    with SessionLocal() as s:
        yield s


def _make_user(db) -> uuid.UUID:
    uid = uuid.uuid4()
    db.execute(
        text("INSERT INTO users (id, email, hashed_password, is_active) VALUES (:i, :e, 'x', true)"),
        {"i": uid, "e": f"live-{uid}@example.test"},
    )
    db.commit()
    return uid


@pytest.fixture()
def users(db):
    created: list[uuid.UUID] = []

    def make() -> uuid.UUID:
        uid = _make_user(db)
        created.append(uid)
        return uid

    yield make
    for uid in created:  # users cascade to documents and chunks
        db.execute(text("DELETE FROM users WHERE id = :i"), {"i": uid})
    db.commit()
