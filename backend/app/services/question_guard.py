"""A cheap lexical check for the semantic query cache (T-B1-1).

Embedding similarity cannot tell "liable" from "not liable" (cosine 0.9959 with the app's
MiniLM embedder), a swapped pair of parties (0.9895) or "within" from "after 30 days" (0.9799).
When semantic matching is switched on (`QUERY_CACHE_SEMANTIC_THRESHOLD` below 1.0) an earlier
answer is therefore reused only if the two questions also pass `may_share_answer`:

1. the same numbers, in the same order (clause 12 is not clause 21, 6 months is not 36);
2. the same negation words (no, not, never, without, -n't, ...);
3. the same capitalised words after the first word, in the same order (names of parties);
4. the same content words in the same order (stop words such as "the", "is", "what", plural
   endings, capitalisation and punctuation may differ). A different word in the same place
   ("accepted" / "rejected", "plaintiff" / "defendant", "first" / "second"), an extra word
   ("costs to the tenant" / "costs against the tenant") and a different order of words
   ("A pays B" / "B pays A") all mean a different question.

It is deliberately strict: it lets through little more than an exact repeat with different
stop words, plural endings or punctuation. It is a heuristic, not a proof, and it was written
with the tester's 40 failing pairs in view, so the rate measured on them (README "Redis") is a
best case, not a guarantee. A reworded question that is merely a synonym ("damages" for
"compensation") or has an extra word is a miss, which is the safe direction.
"""
import re
import unicodedata

_NUMBER = re.compile(r"\d+(?:[.,]\d+)*")
_WORD = re.compile(r"[^\W\d_]+(?:'[^\W\d_]+)?", re.UNICODE)

_NEGATIONS = frozenset(
    {"no", "not", "never", "none", "nor", "neither", "without", "cannot", "nobody", "nothing",
     "nowhere", "hardly", "barely", "unless", "except", "excluding", "exclude", "excludes",
     "excluded"}
)

# Words that carry no case-specific meaning; everything else is a "content word".
_STOPWORDS = frozenset(
    ["a", "an", "the", "this", "that", "these", "those", "of", "to", "for", "in", "on", "at", "by", "with", "from", "as", "and", "or", "but", "if", "then", "than", "is", "are", "was", "were", "be", "been", "being", "am", "do", "does", "did", "done", "has", "have", "had", "having", "will", "would", "shall", "should", "can", "could", "may", "might", "must", "what", "which", "who", "whom", "whose", "when", "where", "why", "how", "whether", "there", "here", "it", "its", "i", "me", "my", "we", "our", "you", "your", "he", "she", "they", "them", "their", "his", "her", "any", "all", "some", "about", "please", "tell", "explain", "say", "says", "said"]
)


def _numbers(text: str) -> list[str]:
    return [m.replace(",", "") for m in _NUMBER.findall(text)]


def _words(text: str) -> list[str]:
    return _WORD.findall(unicodedata.normalize("NFKC", text))


def _negations(words: list[str]) -> list[str]:
    found = []
    for w in words:
        low = w.casefold()
        if low in _NEGATIONS or low.endswith("n't") or low.endswith("n’t"):
            found.append("not" if low.endswith(("n't", "n’t")) else low)
    return found


def _capitalised(words: list[str]) -> list[str]:
    """Capitalised words after the first word (the first one is capitalised anyway); words
    written entirely in capitals count too (acronyms such as RERA)."""
    return [w for w in words[1:] if w[0].isupper()]


def _stem(word: str) -> str:
    w = word.casefold()
    for suffix in ("ies", "es", "s"):
        if w.endswith(suffix) and len(w) - len(suffix) >= 3:
            return w[: -len(suffix)] + ("y" if suffix == "ies" else "")
    return w


def _content(words: list[str]) -> list[str]:
    out = []
    for w in words:
        low = w.casefold()
        if low in _STOPWORDS or low in _NEGATIONS:
            continue
        out.append(_stem(w))
    return out


def may_share_answer(first: str, second: str) -> bool:
    """True if two questions are similar enough in wording that one cached answer may serve
    both (the caller also requires the embedding similarity). See the module docstring."""
    if _numbers(first) != _numbers(second):
        return False
    w1, w2 = _words(first), _words(second)
    if not w1 or not w2:
        return False
    if _negations(w1) != _negations(w2):
        return False
    if _capitalised(w1) != _capitalised(w2):
        return False
    return _content(w1) == _content(w2)
