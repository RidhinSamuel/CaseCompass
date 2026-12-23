"""D4 / T-B2-7, T-B2-8: a case id with no visible character is blank, in Python and in SQL."""
import re
import unicodedata

import pytest

from app.schemas.document import (
    DocumentCreate,
    SearchRequest,
    blank_case_id_pattern,
    clean_case_id,
    is_blank_case_id,
)

pytestmark = pytest.mark.unit

BLANKS = ["", " ", "\t", "\n", "\u00a0", "\u2003", "\u3000", "\u200b", "\u200d", "\ufeff",
          "\u2060", "\u00ad", "\u200e", " \u200b\t\ufeff ", "\U000e0020",
          "\u0301", "\u3164", "\u115f", "\u1160", "\uffa0", "\u2800", "\u034f", "\ufe0f",
          "\u17b4", "\u17b5", "\u180b", "\U000e0100"]
REAL = ["C-1", " a ", "a\u200b", "\u200bA", "\u00e9", "0", "-", "\u200b1", "e\u0301"]


@pytest.mark.parametrize("blank", BLANKS)
def test_blank_ids_become_none_on_every_write_path(blank):
    assert is_blank_case_id(blank)
    assert clean_case_id(blank) is None
    assert DocumentCreate(title="t", raw_text="x", case_id=blank).case_id is None
    assert SearchRequest(query="q", case_id=blank).case_id is None


@pytest.mark.parametrize("real", REAL)
def test_ids_with_a_visible_character_are_kept_exactly(real):
    assert not is_blank_case_id(real)
    assert clean_case_id(real) == real


def test_the_sql_pattern_matches_exactly_what_python_calls_blank():
    pattern = re.compile(blank_case_id_pattern())
    for value in BLANKS:
        assert pattern.search(value), repr(value)
    for value in REAL:
        assert not pattern.search(value), repr(value)
    # every single character: the two rules agree (planes 0-1 and the tag block)
    for cp in (*range(0x20000), *range(0xE0000, 0xE1000)):
        if 0xD800 <= cp <= 0xDFFF:
            continue
        ch = chr(cp)
        # NUL is refused before this rule applies and is left out of the SQL class (T-R4-1)
        expected = cp != 0 and (ch.isspace() or unicodedata.category(ch) in ("Cf", "Mn", "Cc")
                                or cp in (0x115F, 0x1160, 0x2800, 0x3164, 0xFFA0, 0xFFFC))
        assert bool(pattern.search(ch)) is expected, hex(cp)


def test_the_pattern_is_ascii_and_short_enough_to_send_as_a_parameter():
    pattern = blank_case_id_pattern()
    assert pattern.isascii() and len(pattern) < 20000
