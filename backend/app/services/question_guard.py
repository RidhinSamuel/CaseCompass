"""A lexical check for the semantic query cache (T-B1-1, T-B1-10).

Embedding similarity cannot tell "liable" from "not liable" (cosine 0.9959 with the app's
MiniLM embedder), a swapped pair of parties (0.9895), "within" from "after 30 days" (0.9799),
"must" from "may", "by" from "to", "and" from "or", "> 5000" from "< 5000", "-500" from "500" or
"12(a)" from "12(i)" (all above 0.95). When semantic matching is switched on
(`QUERY_CACHE_SEMANTIC_THRESHOLD` below 1.0) an earlier answer is therefore reused only if the
two questions also pass `may_share_answer`, which compares the WHOLE token sequence:

1. every word counts, function words included (modal verbs, prepositions, conjunctions,
   quantifiers, pronouns, wh-words, auxiliaries), in the same order;
2. every number counts, in the same order, and so does every symbol that can change a figure or
   a direction: comparison and arithmetic signs (`<`, `>`, `>=`, `=`, `+`), a minus sign before a
   digit, currency symbols, `%`, `/`, `&`, fractions and superscripts, and the letter or numeral
   in brackets of a sub-clause such as `12(a)` (kept with its case);
3. capitalised words after the first word (names of parties, a month as against "may") keep
   their capitals.

Only the following may differ: capitalisation of ordinary words, punctuation (including
hyphens between words), whitespace, the articles "a", "an", "the" and "please", and regular plural
endings (-s, -es, -ies). Everything else is a different question, so a reused answer needs the
same words, which makes the guard much stricter than a stop-word list: a synonym, an extra
word or "tell me ..." / "explain ..." in front is a miss, which is the safe direction.

What remains (T-B1-10): this is still a heuristic over spelling, not understanding. It cannot
tell two questions apart that use the same words in the same order but mean different things, and
it cannot join two questions that mean the same thing with different words ("5" / "five",
"damages" / "compensation": a miss, the safe direction). Regular plural endings are treated as
the same word (claims / claim), so a question that depends on singular against plural is not
separated. It was
tested on the 40 pairs of the first tester, the 54 of the retester (`test_b1_retest.py`) and the
bypass classes in `test_d4_question_guard.py`. Semantic matching stays OFF by default
(`QUERY_CACHE_SEMANTIC_THRESHOLD=1.0`).
"""
import re
import unicodedata

# One token: a number, a bracketed sub-clause such as (a) / (iii) / (2), a word (with one
# apostrophe part: isn't), a minus sign directly before a digit, or any other single character
# (kept only if it is a symbol or a number-like character, see `_KEPT_PUNCTUATION`).
_TOKEN = re.compile(
    r"\d+(?:[.,]\d+)*"
    r"|\([^()\s]{1,4}\)"
    r"|[^\W\d_]+(?:'[^\W\d_]+)?"
    r"|[-\u2212\u2013\u2014](?=\d)"
    r"|\S"
)
_THOUSANDS = re.compile(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?")
_KEPT_PUNCTUATION = frozenset("%/&@#\u00b0")
_FREE_WORDS = frozenset({"a", "an", "the", "please"})


def _tokens(text: str) -> list[str]:
    """The comparable tokens of a question, in order (see the module docstring)."""
    text = unicodedata.normalize("NFKC", text).replace("\u2019", "'")
    out: list[str] = []
    for m in _TOKEN.finditer(text):
        tok = m.group()
        first = tok[0]
        if first.isdigit():
            # 5,000 is 5000, but a decimal comma (1,5) is not 15
            out.append(tok.replace(",", "") if _THOUSANDS.fullmatch(tok) else tok)
        elif first == "(" and len(tok) > 1:
            out.append(tok)  # a sub-clause marker keeps its case: (a) is not (A)
        elif first.isalpha():
            low = tok.casefold()
            if low not in _FREE_WORDS:
                out.append(_stem(low))
        elif first in "-\u2212\u2013\u2014":
            if len(tok) == 1 and m.end() < len(text) and text[m.end()].isdigit():
                out.append("-")  # a minus or range sign before a digit
        elif first in _KEPT_PUNCTUATION or unicodedata.category(first)[0] in "SN":
            out.append(tok)  # comparison and currency signs, fractions, superscripts, %, ...
    return out


def _stem(word: str) -> str:
    """Regular plural endings are the same word: claims / claim, parties / party."""
    for suffix in ("ies", "es", "s"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            return word[: -len(suffix)] + ("y" if suffix == "ies" else "")
    return word


def _capitalised(text: str) -> list[str]:
    """Capitalised words after the first word (the first one is capitalised anyway); words
    written entirely in capitals count too (acronyms such as RERA)."""
    words = re.findall(r"[^\W\d_]+", unicodedata.normalize("NFKC", text))
    return [w for w in words[1:] if w[0].isupper()]


def may_share_answer(first: str, second: str) -> bool:
    """True if two questions are the same in wording (up to the differences listed in the module
    docstring), so that one cached answer may serve both. The caller also requires the
    embedding similarity."""
    t1, t2 = _tokens(first), _tokens(second)
    if not t1 or not t2 or t1 != t2:
        return False
    return _capitalised(first) == _capitalised(second)
