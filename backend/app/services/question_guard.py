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
hyphens between words), whitespace, the articles "a", "an", "the" and "please", and ONE regular plural
ending (-s, -es, -ies) per question pair; NFC folding only (a superscript is its own `^n` token). Everything else is a different question, so a reused answer needs the
same words, which makes the guard much stricter than a stop-word list: a synonym, an extra
word or "tell me ..." / "explain ..." in front is a miss, which is the safe direction.

What remains (T-B1-10): this is still a heuristic over spelling, not understanding. It cannot
tell two questions apart that use the same words in the same order but mean different things, and
it cannot join two questions that mean the same thing with different words ("5" / "five",
"damages" / "compensation": a miss, the safe direction). One regular plural ending per
pair is ignored (claims / claim), so a question that depends on singular against plural is not
separated; two or more plural differences make the pair different. The articles stay free
("Can a court" / "Can the court" passes). It was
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


_SUPERSCRIPTS = {ord(c): f"^{d}" for d, c in enumerate("\u2070\u00b9\u00b2\u00b3\u2074\u2075\u2076\u2077\u2078\u2079")}
# After a minus sign these mean it is a sign, not a hyphen between words.
_SIGN_FOLLOWERS = "([."


def _tokens(text: str) -> list[str]:
    """The comparable tokens of a question, in order (see the module docstring). Folded with NFC,
    not NFKC (T-D4-2): compatibility folding would turn `10²` into `102`; superscripts become an
    explicit `^n` token instead."""
    text = unicodedata.normalize("NFC", text).replace("\u2019", "'").translate(_SUPERSCRIPTS)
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
                out.append(low)
        elif first in "-\u2212\u2013\u2014":
            nxt = text[m.end()] if m.end() < len(text) else ""
            if len(tok) == 1 and nxt and (
                nxt.isdigit() or nxt in _SIGN_FOLLOWERS or unicodedata.category(nxt) == "Sc"
            ):
                out.append("-")  # a minus or range sign before a number, currency sign or bracket
        elif first in _KEPT_PUNCTUATION or unicodedata.category(first)[0] in "SN":
            out.append(tok)  # comparison and currency signs, fractions, superscripts, %, ...
    return out


def _plural_of(short: str, long: str) -> bool:
    """`long` is `short` with a regular plural (or verb -s) ending: claim / claims, party / parties."""
    return long in (short + "s", short + "es") or (
        short.endswith("y") and long == short[:-1] + "ies"
    )


def _same_tokens(t1: list[str], t2: list[str]) -> bool:
    """Equal token lists, except that ONE word may differ by a regular plural ending. One plural
    difference is harmless (claim / claims); several (`party owes debts` / `parties owe debt`)
    are a different sentence (T-D4-2)."""
    if len(t1) != len(t2):
        return False
    plural_diffs = 0
    for x, y in zip(t1, t2, strict=True):
        if x == y:
            continue
        short, long = sorted((x, y), key=len)
        if len(short) >= 3 and short.isalpha() and _plural_of(short, long):
            plural_diffs += 1
            if plural_diffs > 1:
                return False
        else:
            return False
    return True


def _capitalised(text: str) -> list[str]:
    """Capitalised words after the first word (the first one is capitalised anyway); words
    written entirely in capitals count too (acronyms such as RERA)."""
    words = re.findall(r"[^\W\d_]+", unicodedata.normalize("NFC", text))
    return [w for w in words[1:] if w[0].isupper()]


def may_share_answer(first: str, second: str) -> bool:
    """True if two questions are the same in wording (up to the differences listed in the module
    docstring), so that one cached answer may serve both. The caller also requires the
    embedding similarity."""
    t1, t2 = _tokens(first), _tokens(second)
    if not t1 or not t2 or not _same_tokens(t1, t2):
        return False
    return _capitalised(first) == _capitalised(second)
