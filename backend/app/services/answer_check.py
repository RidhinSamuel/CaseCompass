"""Value-based support check behind `rag.check_answer` (T-D1-4, fixed false positives T-R1-1).

The question it answers: does every figure in the model's answer have support in the passages the
answer cites? Figures are compared as normalised VALUES, not as strings, so a correct answer that
writes a value differently from the passage is not blocked:

* number words and digits ("six" = 6, "twenty-one thousand" = 21000), `%` / "percent" / "per cent";
* thousands separators including Indian grouping (3,50,000), trailing zeros ($143,120.00 = $143,120);
* multipliers lakh / crore / million / billion / thousand / hundred ("3.5 lakh" = 350000);
* years <-> months and weeks <-> days when the answer's figure carries such a unit ("two years" =
  "24 months"); these conversions never support a figure written without a time unit;
* dates in common formats (12.03.2020, 12/03/2020, 2020-03-12, 12 March 2020, March 12, 2020,
  "March 2020"), compared as (year, month, day) and allowed to be less specific in the answer;
* a derived total or difference, only when the answer says so ("total", "balance", ...), built from
  two or three figures of the cited passages.

Ignored in the answer: citation markers, list markers ("1." "2."), ordinals (3rd), section / clause /
article references ("Section 14.2(b)"), number words without a unit ("one of two parties").

What is deliberately NOT relaxed: a value that no cited passage states (an invented figure, or the
figure of a passage the answer does not cite) is still unsupported, and a decimal is not supported by
its integer part (9.5% is not 9%).
"""
import itertools
import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation

# --- citations -------------------------------------------------------------------------------

_LABEL = r"(?:(?:passages?|sources?|documents?)\s*[:#]?\s*)"
_RANGE = r"\d{1,3}(?:\s*(?:-|\u2013|\u2014|to)\s*\d{1,3})?"
_LIST = rf"{_LABEL}?{_RANGE}(?:\s*(?:,|;|and|&)\s*{_LABEL}?{_RANGE})*"
# `[1]`, `[1, 2]`, `[1-2]`, `[Passage 1]`; a round bracket only counts when it says "Passage".
_CITE = re.compile(
    rf"\[\s*{_LIST}\s*\]|\(\s*{_LABEL}{_RANGE}(?:\s*(?:,|;|and|&)\s*{_LABEL}?{_RANGE})*\s*\)",
    re.IGNORECASE,
)
_CITE_NUMS = re.compile(r"(\d{1,3})(?:\s*(?:-|\u2013|\u2014|to)\s*(\d{1,3}))?", re.IGNORECASE)


def split_citations(answer: str, n_passages: int) -> tuple[set[int], str]:
    """Return (cited passage numbers that exist, answer text with the valid citation markers
    removed). A marker naming no existing passage stays in the text, so a bracketed figure such
    as "(18)" or "[2020]" is still checked as a number."""
    cited: set[int] = set()

    def sub(m: re.Match) -> str:
        found = set()
        for lo, hi in _CITE_NUMS.findall(m.group(0)):
            lo_i = int(lo)
            hi_i = int(hi) if hi else lo_i
            if hi_i < lo_i or hi_i - lo_i > 50:
                hi_i = lo_i
            found.update(range(lo_i, hi_i + 1))
        valid = {n for n in found if 1 <= n <= n_passages}
        if not valid:
            return m.group(0)
        cited.update(valid)
        return " "

    return cited, _CITE.sub(sub, answer)


# --- dates -----------------------------------------------------------------------------------

_MONTH_NAMES = {
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6, "july": 7,
    "august": 8, "september": 9, "october": 10, "november": 11, "december": 12,
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "jun": 6, "jul": 7, "aug": 8, "sept": 9, "sep": 9,
    "oct": 10, "nov": 11, "dec": 12,
}
_MON = (
    r"(?:january|february|march|april|may|june|july|august|september|october|november|december"
    r"|jan|feb|mar|apr|jun|jul|aug|sept|sep|oct|nov|dec)\.?"
)
_ORD = r"(?:st|nd|rd|th)?"
_DATE_PATTERNS = [
    ("iso", re.compile(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b")),
    ("num", re.compile(r"\b(\d{1,2})[./-](\d{1,2})[./-](\d{4})\b")),
    ("dmy", re.compile(rf"\b(\d{{1,2}}){_ORD}\s+(?:of\s+)?({_MON})\b,?\s+(\d{{4}})\b", re.I)),
    ("mdy", re.compile(rf"\b({_MON})\s+(\d{{1,2}}){_ORD},?\s+(\d{{4}})\b", re.I)),
    ("my", re.compile(rf"\b({_MON}),?\s+(\d{{4}})\b", re.I)),
    ("dm", re.compile(rf"\b(\d{{1,2}}){_ORD}\s+(?:of\s+)?({_MON})\b", re.I)),
    ("md", re.compile(rf"\b({_MON})\s+(\d{{1,2}}){_ORD}\b", re.I)),
]
Date = tuple  # (year|None, month, day|None)


def _month(name: str) -> int:
    return _MONTH_NAMES[name.lower().rstrip(".")]


def _valid(y, m, d) -> bool:
    return 1 <= m <= 12 and (d is None or 1 <= d <= 31)


def extract_dates(text: str) -> tuple[list[list[Date]], str]:
    """Find dates; return (list of dates, each a list of alternative readings, text with the dates
    blanked out). `12.03.2020` has two readings (day first, month first) when both are valid."""
    found: list[list[Date]] = []
    for kind, pat in _DATE_PATTERNS:

        def sub(m: re.Match, kind=kind) -> str:
            g = m.groups()
            alts: list[Date] = []
            if kind == "iso":
                alts = [(int(g[0]), int(g[1]), int(g[2]))]
            elif kind == "num":
                a, b, y = int(g[0]), int(g[1]), int(g[2])
                alts = [(y, b, a), (y, a, b)]
            elif kind == "dmy":
                alts = [(int(g[2]), _month(g[1]), int(g[0]))]
            elif kind == "mdy":
                alts = [(int(g[2]), _month(g[0]), int(g[1]))]
            elif kind == "my":
                alts = [(int(g[1]), _month(g[0]), None)]
            elif kind == "dm":
                alts = [(None, _month(g[1]), int(g[0]))]
            elif kind == "md":
                alts = [(None, _month(g[0]), int(g[1]))]
            alts = [a for a in alts if _valid(*a)]
            if not alts:
                return m.group(0)
            found.append(list(dict.fromkeys(alts)))
            return " "

        text = pat.sub(sub, text)
    return found, text


def _date_supported(alts: list[Date], known: set[Date]) -> bool:
    for y, m, d in alts:
        for ky, km, kd in known:
            if (y is None or y == ky) and m == km and (d is None or d == kd):
                return True
    return False


# --- numbers ---------------------------------------------------------------------------------

_UNITS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
    "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
    "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19,
}
_TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70,
         "eighty": 80, "ninety": 90}
_SCALES = {"thousand": 10**3, "lakh": 10**5, "lakhs": 10**5, "lac": 10**5, "lacs": 10**5,
           "million": 10**6, "millions": 10**6, "crore": 10**7, "crores": 10**7,
           "billion": 10**9, "billions": 10**9}
_MULT = {**_SCALES, "hundred": 100, "hundreds": 100, "thousands": 10**3}
_TIME = {"year": "year", "years": "year", "yr": "year", "yrs": "year", "month": "month",
         "months": "month", "week": "week", "weeks": "week", "day": "day", "days": "day"}
_WORD_UNIT_OK = set(_TIME) | set(_MULT) | {
    "percent", "per", "rupees", "rupee", "dollars", "dollar", "pounds", "euros", "judges",
    "installments", "instalments", "times",
}
_WORD = re.compile(r"[A-Za-z]+")

_NUM = re.compile(
    r"(?<![\w])(?P<int>\d{1,3}(?:,\d{2,3})+|\d+)(?P<frac>(?:\.\d+)*)"
    r"(?:\s*-?\s*(?P<unit>%|[A-Za-z]+))?"
)
_ORDINAL = re.compile(r"\b\d+(?:st|nd|rd|th)\b", re.I)
_SECTION_WORD = (
    r"(?:sections?|sec\.?|ss?\.|sub-?sections?|clauses?|articles?|art\.|paragraphs?|paras?\.?"
    r"|rules?|schedules?|regulations?|chapter|\u00a7+)"
)
_REF = r"\d+(?:\.\d+)*(?:\s*\([A-Za-z0-9]+\))*"
_SECTION_REF = re.compile(
    rf"(?<![\w.]){_SECTION_WORD}\s*{_REF}(?:\s*(?:,|and|to|-|\u2013|&)\s*{_REF})*"
    r"(?!\s*(?:%|per\s*cent|percent|months?|years?|days?|weeks?|lakhs?|crores?|million|thousand))",
    re.I,
)
_SECTION_BEFORE = re.compile(rf"{_SECTION_WORD}\s*$", re.I)
# "1." "2." at the start of a line or after a sentence end, followed by a capital letter or bracket
_LIST_MARKER = re.compile(r"(?:(?<=^)|(?<=\n)|(?<=[.;:!?]\s)|(?<=[.;:!?]))\s*\d{1,2}[.)](?=\s+[A-Z(\[])")
_DERIVE = re.compile(
    r"\b(?:total|sum|combined|aggregate|altogether|in all|overall|difference|balance|remaining|"
    r"outstanding|net|less|deduct\w*|add\w*)\b", re.I)


def _dec(s: str) -> Decimal | None:
    try:
        return Decimal(s.replace(",", "")).normalize()
    except InvalidOperation:
        return None


def _word_runs(text: str):
    """Yield (value, end_position, following_word) for each run of number words."""
    words = list(_WORD.finditer(text))
    i = 0
    while i < len(words):
        w = words[i].group(0).lower()
        if w not in _UNITS and w not in _TENS and w not in _MULT:
            i += 1
            continue
        total = Decimal(0)
        cur = Decimal(0)
        seen_number = False
        j = i
        while j < len(words):
            wj = words[j].group(0).lower()
            if j > i and not re.fullmatch(r"[\s\-]+", text[words[j - 1].end():words[j].start()]):
                break
            if wj in _UNITS:
                cur += _UNITS[wj]
                seen_number = True
            elif wj in _TENS:
                cur += _TENS[wj]
                seen_number = True
            elif wj in ("hundred", "hundreds"):
                cur = (cur or Decimal(1)) * 100
                seen_number = True
            elif wj in _SCALES or wj == "thousands":
                total += (cur or Decimal(1)) * _MULT[wj]
                cur = Decimal(0)
                seen_number = True
            elif wj == "and" and j + 1 < len(words) and words[j + 1].group(0).lower() in {
                *_UNITS, *_TENS
            } and seen_number:
                pass
            else:
                break
            j += 1
        if seen_number and j > i and (wj_last := words[j - 1].group(0).lower()) != "and":
            nxt = words[j].group(0).lower() if j < len(words) and re.fullmatch(
                r"\s*-?\s*", text[words[j - 1].end():words[j].start()]) else ""
            pure_scale = wj_last in _MULT and j - i == 1
            if not pure_scale:
                yield total + cur, words[j - 1].end(), nxt
        i = max(j, i + 1)


@dataclass
class Support:
    """Values the cited passages state."""
    plain: set[Decimal] = field(default_factory=set)
    time_converted: set[Decimal] = field(default_factory=set)
    dates: set[Date] = field(default_factory=set)
    amounts: list[Decimal] = field(default_factory=list)  # figures only (no date parts)


def _add_time(sup: Support, value: Decimal, unit: str) -> None:
    if unit == "year":
        sup.time_converted.add((value * 12).normalize())
    elif unit == "month" and value % 12 == 0:
        sup.time_converted.add((value / 12).normalize())
    elif unit == "week":
        sup.time_converted.add((value * 7).normalize())
    elif unit == "day" and value % 7 == 0:
        sup.time_converted.add((value / 7).normalize())


def collect_support(passages: list[str]) -> Support:
    sup = Support()
    for text in passages:
        dates, text = extract_dates(text)
        for alts in dates:
            for y, _m, d in alts:
                sup.dates.add((y, _m, d))
                if y is not None:
                    sup.plain.add(Decimal(y))
                if d is not None:
                    sup.plain.add(Decimal(d))
        for m in _NUM.finditer(text):
            frac = m.group("frac")
            unit = (m.group("unit") or "").lower()
            if frac.count(".") >= 2:  # 4.2.1 : a section number, support each prefix
                parts = (m.group("int") + frac).split(".")
                for k in range(1, len(parts)):
                    v = _dec(".".join(parts[:k]))
                    if v is not None:
                        sup.plain.add(v)
                continue
            v = _dec(m.group("int") + frac)
            if v is None:
                continue
            if frac and (text[m.end(): m.end() + 1] == "(" or _SECTION_BEFORE.search(text[: m.start()])):
                iv = _dec(m.group("int"))
                if iv is not None:
                    sup.plain.add(iv)
            mult = _MULT.get(unit, 1)
            v = (v * mult).normalize()
            sup.plain.add(v)
            sup.amounts.append(v)
            if unit in _TIME:
                _add_time(sup, v, _TIME[unit])
        for v, _end, nxt in _word_runs(text):
            v = v.normalize()
            sup.plain.add(v)
            sup.amounts.append(v)
            if nxt in _TIME:
                _add_time(sup, v, _TIME[nxt])
    return sup


@dataclass
class Claim:
    value: Decimal
    time: bool = False
    text: str = ""


def claims_in_answer(text: str) -> tuple[list[Claim], list[list[Date]]]:
    """The figures and dates an answer asserts (citation markers already removed)."""
    text = _LIST_MARKER.sub(" ", text)
    dates, text = extract_dates(text)
    text = _ORDINAL.sub(" ", text)
    text = _SECTION_REF.sub(" ", text)
    claims: list[Claim] = []
    for m in _NUM.finditer(text):
        if m.group("frac").count(".") >= 2:
            continue
        v = _dec(m.group("int") + m.group("frac"))
        if v is None:
            continue
        unit = (m.group("unit") or "").lower()
        v = (v * _MULT.get(unit, 1)).normalize()
        claims.append(Claim(v, unit in _TIME, m.group(0).strip()))
    for v, _end, nxt in _word_runs(text):
        if nxt in _WORD_UNIT_OK:
            claims.append(Claim(v.normalize(), nxt in _TIME, f"{v} {nxt}"))
    return claims, dates


def _derivable(value: Decimal, amounts: list[Decimal]) -> bool:
    vals = list(dict.fromkeys(a for a in amounts if a != 0))[:40]
    for a, b in itertools.combinations(vals, 2):
        if a + b == value or abs(a - b) == value:
            return True
    return any(a + b + c == value for a, b, c in itertools.combinations(vals, 3))


def unsupported_values(answer_text: str, passages: list[str]) -> list[str]:
    """Figures and dates in `answer_text` that none of `passages` states (as a value)."""
    claims, dates = claims_in_answer(answer_text)
    sup = collect_support(passages)
    derive = bool(_DERIVE.search(answer_text))
    missing: list[str] = []
    for alts in dates:
        if not _date_supported(alts, sup.dates):
            missing.append(str(alts[0]))
    for c in claims:
        if c.value in sup.plain or (c.time and c.value in sup.time_converted):
            continue
        if derive and _derivable(c.value, sup.amounts):
            continue
        missing.append(c.text or str(c.value))
    return missing
