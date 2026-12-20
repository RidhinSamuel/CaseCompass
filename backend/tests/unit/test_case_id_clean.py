"""`case_id` normalisation on the JSON create and search bodies (T-B2-1, T-B2-3)."""
import uuid
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from app.api.deps import get_current_user
from app.db.session import get_db
from app.schemas.document import DocumentCreate, SearchRequest, clean_case_id

pytestmark = pytest.mark.unit


@pytest.mark.parametrize("blank", ["", " ", "\t\n  "])
def test_blank_becomes_none(blank):
    assert clean_case_id(blank) is None
    assert DocumentCreate(title="t", raw_text="x", case_id=blank).case_id is None
    assert SearchRequest(query="q", case_id=blank).case_id is None


def test_real_ids_are_kept_exactly():
    assert clean_case_id(None) is None
    assert clean_case_id(" a b ") == " a b "
    assert DocumentCreate(title="t", raw_text="x", case_id="C-1").case_id == "C-1"


def test_nul_is_rejected_in_bodies():
    with pytest.raises(ValidationError):
        DocumentCreate(title="t", raw_text="x", case_id="a\x00b")
    with pytest.raises(ValidationError):
        SearchRequest(query="q", case_id="\x00")


def test_nul_in_case_path_is_404_without_a_query(app, client):
    class NoDb:
        def execute(self, _stmt):
            raise AssertionError("must not query")

    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id=uuid.uuid4())
    app.dependency_overrides[get_db] = lambda: NoDb()
    try:
        assert client.get("/api/cases/%00").status_code == 404
        assert client.get("/api/cases/a%00b").status_code == 404
    finally:
        app.dependency_overrides.clear()
