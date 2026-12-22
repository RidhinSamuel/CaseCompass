"""Value-based support check behind `rag.check_answer` (T-D1-4, fixed false positives T-R1-1).

The question it answers: does every figure in the model's answer have support in the passages the
answer cites? Figures are compared as normalised VALUES, not as strings, so a correct answer that
writes a value differently from the passage is not blocked:

* number words and digits ("six" = 6, "twenty-one thousand" = 21000), `%` / "percent" / "per cent",
  figures glued to letters (`Rs18000` is read as 18000);
* thousands separators including Indian grouping (3,50,000) and a space after a currency mark
  (`Rs 12 000`), trailing zeros ($143,120.00 = $143,120);
* multipliers lakh / crore / million / billion / thousand / hundred, also compounds
  ("3.5 lakh" = "3 lakh 50 thousand" = 350000);
* durations converted into the unit the ANSWER names, years <-> months and weeks <-> days
  ("two years" = "24 months" = "1.5 years", "2 years and 9 months" = "33 months"); "2 years" never
  supports "24 days";
* dates in common formats (12.03.2020, 12/03/20, 2020-03-12, 12 March 2020, March 12, 2020,
  12-Mar-2020, "this 12th day of March, 2020"), compared as (year, month, day) and allowed to be
  less specific in the answer; a numeric date has two readings and is accepted only when exactly
  one passage date matches one of them; times of day (10:30 am = 10.30 a.m.);
* a derived total or difference, only when the answer says total / sum / combined / altogether /
  together / in all / balance / difference / remaining near the figure and the figure is the exact
  sum of two or three (difference of two) figures that the answer names and a cited passage states.

Ignored in the answer: citation markers (a number inside a marker that is not a passage, as in
`[1, 18]`, is kept and checked), list markers ("1." "2."), ordinals (3rd), law-report abbreviations
(`S.E.2d`), section / clause / article references ("Section 14.2(b)"), number words without a unit
("one of two parties").

Linear time: whitespace runs are collapsed first and no pattern backtracks over a run or can start
inside a digit run, so a hostile 20 KB answer is checked in well under 0.1 s.

What is deliberately NOT relaxed: a value that no cited passage states (an invented figure, or the
figure of a passage the answer does not cite) is still unsupported, and a decimal is not supported by
its integer part (9.5% is not 9%).
"""
import bisect
import itertools
import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation

# --- citations -------------------------------------------------------------------------------

_LABEL = r"(?:(?:passages?|sources?|documents?)\s*[:#]?\s*)"
_RANGE = r"\d{1,3}(?:\s*(?:-|\u2013|\u2014|to)\s*\d{1,3})?"
_SEP = r"(?:\s*(?:,|;|and|&)\s*)"
_LIST = rf"{_LABEL}?{_RANGE}(?:{_SEP}{_LABEL}?{_RANGE})*"
_LABELLED = rf"{_LABEL}{_RANGE}(?:{_SEP}{_LABEL}?{_RANGE})*"
# `[1]`, `[1, 2]`, `[1-2]`, `[Passage 1]`; a round bracket or plain prose ("According to Passage
# 1") only counts when it says "Passage".
_CITE = re.compile(
    rf"\[\s*{_LIST}\s*\]|\(\s*{_LABELLED}\s*\)|\b{_LABELLED}(?!\d)",
    re.IGNORECASE,
)
_CITE_NUMS = re.compile(r"(\d{1,3})(?:\s*(?:-|\u2013|\u2014|to)\s*(\d{1,3}))?", re.IGNORECASE)


def split_citations(answer: str, n_passages: int) -> tuple[set[int], str]:
    """Return (cited passage numbers that exist, answer text with the valid citation markers
    removed). A marker naming no existing passage stays in the text, and a number inside a
    marker that is not a passage (`[1, 18]`) is kept in the text too, so it is checked as a
    figure like a bracketed "(18)" or "[2020]"."""
    cited: set[int] = set()

    def sub(m: re.Match) -> str:
        found: set[int] = set()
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
        return " " + " ".join(str(n) for n in sorted(found - valid)) + " "

    return cited, _CITE.sub(sub, answer)


# --- text clean-up (linear time) -----------------------------------------------------------------


def _squash(text: str) -> str:
    """Collapse every run of whitespace to one space (newlines kept, empty lines dropped), so the
    patterns below never see a long whitespace run (a pattern with `\\s*` is quadratic on one)."""
    return "\n".join(" ".join(line.split()) for line in text.split("\n") if line.strip())


# Law-report abbreviations such as `S.E.2d`, `SE2d`, `F.3d`, `N.E. 2d` are not figures.
_REPORTER = re.compile(r"\b(?:[A-Z][A-Za-z]{0,3}\.? ?){1,3}[23]d\b")
# `Rs 12 000`, `$ 1 200 000`: a space as thousands separator, only right after a currency mark.
_SPACE_GROUP = re.compile(r"((?:Rs\.?|INR|USD|EUR|[$\u20b9\u20ac\u00a3]) ?)(\d{1,3}(?: \d{3})+)(?!\d)")


def _clean(text: str) -> str:
    text = _squash(text)
    text = _REPORTER.sub(" ", text)
    return _SPACE_GROUP.sub(lambda m: m.group(1) + m.group(2).replace(" ", ""), text)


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
# `12 March 2020`, `12th day of March, 2020`, `12-Mar-2020`, `12/Mar/2020`
_DMY_SEP = r"(?: (?:day )?(?:of )?|-|/)"
_DATE_PATTERNS = [
    ("iso", re.compile(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b")),
    ("num", re.compile(r"\b(\d{1,2})[./-](\d{1,2})[./-](\d{4})\b")),
    # a two-digit year (`31-Dec-99`, `12 Mar 22`) is read unless a unit word follows (`12 March 22 days`)
    ("dmy", re.compile(rf"\b(\d{{1,2}}){_ORD}{_DMY_SEP}({_MON})(?:,? ?|-|/)(\d{{4}}\b|\d{{2}}\b(?!\d|\s?(?:%|days?|months?|years?|weeks?|times|people|persons|lakhs?|crores?|thousand|hundred)))", re.I)),
    ("mdy", re.compile(rf"\b({_MON}) (\d{{1,2}}){_ORD},? ?(\d{{4}})\b", re.I)),
    ("my", re.compile(rf"\b({_MON}),? ?(\d{{4}})\b", re.I)),
    ("num2", re.compile(r"\b(\d{1,2})[/-](\d{1,2})[/-](\d{2})\b")),
    ("dm", re.compile(rf"\b(\d{{1,2}}){_ORD} (?:day )?(?:of )?({_MON})\b", re.I)),
    ("md", re.compile(rf"\b({_MON}) (\d{{1,2}}){_ORD}\b", re.I)),
]
Date = tuple  # (year|None, month, day|None)


class _Readings(list):
    """The alternative readings of one date, plus the text it was written as (`raw`, lower-cased,
    whitespace collapsed): an answer that repeats a passage date word for word is supported even
    when the passage holds a second date with the day and month swapped (T-R2-4)."""

    def __init__(self, readings, raw: str) -> None:
        super().__init__(readings)
        self.raw = raw


def _month(name: str) -> int:
    return _MONTH_NAMES[name.lower().rstrip(".")]


def _valid(y, m, d) -> bool:
    return 1 <= m <= 12 and (d is None or 1 <= d <= 31)


def extract_dates(text: str) -> tuple[list[list[Date]], str]:
    """Find dates; return (list of dates, each a list of alternative readings, text with the dates
    blanked out). A numeric date such as `12.03.2020` or `12/03/20` has two readings (day first,
    month first) when both are valid; two-digit years mean 2000-2049 and 1950-1999."""
    found: list[list[Date]] = []
    for kind, pat in _DATE_PATTERNS:

        def sub(m: re.Match, kind=kind) -> str:
            g = m.groups()
            alts: list[Date] = []
            if kind == "iso":
                alts = [(int(g[0]), int(g[1]), int(g[2]))]
            elif kind in ("num", "num2"):
                a, b, y = int(g[0]), int(g[1]), int(g[2])
                if kind == "num2":
                    y += 2000 if y < 50 else 1900
                alts = [(y, b, a), (y, a, b)]
            elif kind == "dmy":
                y = int(g[2])
                if len(g[2]) == 2:
                    y += 2000 if y < 50 else 1900
                alts = [(y, _month(g[1]), int(g[0]))]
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
            found.append(_Readings(dict.fromkeys(alts), " ".join(m.group(0).lower().split())))
            return " "

        text = pat.sub(sub, text)
    return found, text


def _date_supported(alts: list[Date], known: list[list[Date]]) -> bool:
    """An answer date is supported when a cited passage has a date that agrees on every field the
    answer gives. `known` holds one list of readings per date in the passages. A numeric answer
    date with two readings (`03/04/2020`) is supported only when exactly ONE passage date matches
    one of them: if two different dates in the passages match its two readings, it is ambiguous
    and counts as unsupported."""
    matched = {
        i for i, group in enumerate(known)
        if any((y is None or y == ky) and m == km and (d is None or d == kd)
               for y, m, d in alts for ky, km, kd in group)
    }
    if len(matched) == 1 or (len(matched) > 1 and len(alts) == 1):
        return True
    raw = getattr(alts, "raw", None)
    return bool(raw) and any(getattr(known[i], "raw", None) == raw for i in matched)


# --- times of day (`10:30 am` = `10.30 a.m.`) ----------------------------------------------------

_TIME_OF_DAY = re.compile(r"\b(\d{1,2})[:.](\d{2}) ?([ap])\.?m\b\.?", re.I)


def _extract_times(text: str) -> tuple[list[tuple[int, int]], str]:
    out: list[tuple[int, int]] = []

    def sub(m: re.Match) -> str:
        h, mi = int(m.group(1)), int(m.group(2))
        if not (1 <= h <= 12 and mi < 60):
            return m.group(0)
        out.append(((h % 12) + (12 if m.group(3).lower() == "p" else 0), mi))
        return " "

    return out, _TIME_OF_DAY.sub(sub, text)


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

# digits only: the unit that may follow is looked at separately (no whitespace backtracking)
_NUM = re.compile(r"(?P<int>\d{1,3}(?:,\d{2,3})+|\d+)(?P<frac>(?:\.\d+)*)")
_UNIT_AFTER = re.compile(r" ?-? ?(?P<unit>%|[A-Za-z]+)")
_ORDINAL = re.compile(r"\b\d+(?:st|nd|rd|th)\b", re.I)
_SECTION_WORD = (
    r"(?:sections?|sec\.?|ss?\.|sub-?sections?|clauses?|articles?|art\.|paragraphs?|paras?\.?"
    r"|rules?|schedules?|regulations?|chapter|\u00a7+)"
)
_REF = r"\d+(?:\.\d+)*(?: ?\([A-Za-z0-9]+\))*"
_SECTION_REF = re.compile(
    rf"(?<![\w.]){_SECTION_WORD} ?{_REF}(?: ?(?:,|and|to|-|\u2013|&) ?{_REF})*"
    r"(?! ?(?:%|per ?cent|percent|months?|years?|days?|weeks?|lakhs?|crores?|million|thousand))",
    re.I,
)
_SECTION_BEFORE = re.compile(rf"{_SECTION_WORD} ?$", re.I)
# "1." "2." at the start of a line or after a sentence end, followed by a capital letter or bracket
_LIST_MARKER = re.compile(r"(?:(?<=^)|(?<=\n)|(?<=[.;:!?] )|(?<=[.;:!?]))\d{1,2}[.)](?= [A-Z(\[])")
_DERIVE = re.compile(
    r"\b(?:total(?:s|led|ling)?|sum|combined|altogether|together|in all|balance|difference|"
    r"remaining)\b", re.I)
_DERIVE_WINDOW = 80
_NUMTXT = r"(\d+(?:\.\d+)?)"
_START = r"(?<![\d.,])"  # a figure starts here (without it every digit of a long number is a start)
# `2 years and 9 months` (total in months), `2 weeks 3 days` (days)
_COMPOUND_TIME = re.compile(
    rf"{_START}{_NUMTXT} ?(years?|yrs?) ?(?:and |, ?|& )?{_NUMTXT} ?(months?)\b"
    rf"|{_START}{_NUMTXT} ?(weeks?) ?(?:and |, ?|& )?{_NUMTXT} ?(days?)\b", re.I)
# `3 lakh 50 thousand`, `1 million 200 thousand`
_COMPOUND_SCALE = re.compile(
    rf"{_START}{_NUMTXT} ?(crores?|lakhs?|lacs?|millions?|billions?) ?(?:and )?{_NUMTXT} ?"
    r"(lakhs?|lacs?|thousand|hundred)\b", re.I)


def _dec(s: str) -> Decimal | None:
    try:
        return Decimal(s.replace(",", "")).normalize()
    except InvalidOperation:
        return None


def _compounds(text: str) -> tuple[list[tuple[Decimal, str | None]], str]:
    """Compound figures as (value, time unit): `2 years and 9 months` -> (33, month),
    `3 lakh 50 thousand` -> (350000, None). Returns the text with them blanked out."""
    out: list[tuple[Decimal, str | None]] = []

    def time_sub(m: re.Match) -> str:
        g = m.groups()
        a, b = (g[0], g[2]) if g[0] is not None else (g[4], g[6])
        big = _dec(a)
        small = _dec(b)
        if big is None or small is None:
            return m.group(0)
        if g[0] is not None:
            out.append(((big * 12 + small).normalize(), "month"))
        else:
            out.append(((big * 7 + small).normalize(), "day"))
        return " "

    def scale_sub(m: re.Match) -> str:
        a, u1, b, u2 = m.groups()
        x, y = _dec(a), _dec(b)
        m1 = _MULT.get(u1.lower().rstrip("s") if u1.lower() not in _MULT else u1.lower())
        m2 = _MULT.get(u2.lower() if u2.lower() in _MULT else u2.lower().rstrip("s"))
        if x is None or y is None or not m1 or not m2 or m2 >= m1:
            return m.group(0)
        out.append(((x * m1 + y * m2).normalize(), None))
        return " "

    text = _COMPOUND_TIME.sub(time_sub, text)
    text = _COMPOUND_SCALE.sub(scale_sub, text)
    return out, text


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
            if j > i and not re.fullmatch(r"[ \-]+", text[words[j - 1].end():words[j].start()]):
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
                r" ?-? ?", text[words[j - 1].end():words[j].start()]) else ""
            pure_scale = wj_last in _MULT and j - i == 1
            if not pure_scale:
                yield total + cur, words[j - 1].end(), nxt
        i = max(j, i + 1)


def _numbers(text: str):
    """Yield (match, value, unit) for each digit token; `unit` is the word or % right after."""
    for m in _NUM.finditer(text):
        um = _UNIT_AFTER.match(text, m.end())
        yield m, (um.group("unit").lower() if um else "")


@dataclass
class Support:
    """Values the cited passages state."""
    plain: set[Decimal] = field(default_factory=set)
    converted: dict[str, set[Decimal]] = field(default_factory=dict)  # time unit -> values
    dates: list[list[Date]] = field(default_factory=list)
    times: set[tuple[int, int]] = field(default_factory=set)
    amounts: list[Decimal] = field(default_factory=list)  # figures only (no date parts)


def _add_time(sup: Support, value: Decimal, unit: str) -> None:
    """A duration also states the same span in the neighbouring unit (years/months, weeks/days)."""
    def put(u: str, v: Decimal) -> None:
        sup.converted.setdefault(u, set()).add(v.normalize())

    put(unit, value)
    if unit == "year":
        put("month", value * 12)
    elif unit == "month":
        put("year", value / 12)
    elif unit == "week":
        put("day", value * 7)
    elif unit == "day":
        put("week", value / 7)


def collect_support(passages: list[str]) -> Support:
    sup = Support()
    for text in passages:
        text = _clean(text)
        for value, unit in _compounds(text)[0]:
            sup.plain.add(value)
            sup.amounts.append(value)
            if unit:
                _add_time(sup, value, unit)
        dates, text = extract_dates(text)
        for alts in dates:
            if alts not in sup.dates:
                sup.dates.append(alts)
            for y, _m, d in alts:
                if y is not None:
                    sup.plain.add(Decimal(y))
                if d is not None:
                    sup.plain.add(Decimal(d))
        times, text = _extract_times(text)
        sup.times.update(times)
        for m, unit in _numbers(text):
            frac = m.group("frac")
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
            v = (v * _MULT.get(unit, 1)).normalize()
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
    unit: str | None = None  # time unit class (year, month, week, day) when the answer gives one
    text: str = ""
    pos: int = 0
    length: int = 0


@dataclass
class Claims:
    figures: list[Claim]
    dates: list[list[Date]]
    times: list[tuple[int, int]]
    text: str  # the cleaned answer text the positions refer to


def claims_in_answer(text: str) -> Claims:
    """The figures, dates and times an answer asserts (citation markers already removed)."""
    text = _clean(text)
    text = _LIST_MARKER.sub(" ", text)
    dates, text = extract_dates(text)
    times, text = _extract_times(text)
    text = _ORDINAL.sub(" ", text)
    text = _SECTION_REF.sub(" ", text)
    figures: list[Claim] = []
    compound, text = _compounds(text)
    for value, unit in compound:
        figures.append(Claim(value, unit, f"{value} {unit or ''}".strip(), -1))
    for m, unit in _numbers(text):
        if m.group("frac").count(".") >= 2:
            continue
        v = _dec(m.group("int") + m.group("frac"))
        if v is None:
            continue
        v = (v * _MULT.get(unit, 1)).normalize()
        figures.append(Claim(v, _TIME.get(unit), m.group(0) + (f" {unit}" if unit else ""),
                             m.start(), m.end() - m.start()))
    for v, end, nxt in _word_runs(text):
        if nxt in _WORD_UNIT_OK:
            figures.append(Claim(v.normalize(), _TIME.get(nxt), f"{v} {nxt}", end, 0))
    return Claims(figures, dates, times, text)


_MAX_DERIVATION_CHECKS = 200  # figures per answer for which a derivation is searched (T-R2-3)


def _derivable(c: Claim, claims: Claims, sup: Support, memo: dict) -> bool:
    """A derived figure is accepted only when the answer says total / sum / combined / balance /
    difference ... within a short distance of it AND it equals the exact sum of two or three, or
    the difference of two, figures that the answer itself names and a cited passage states."""
    if c.pos < 0:
        return False
    lo = max(0, c.pos - _DERIVE_WINDOW)
    near = claims.text[lo: c.pos + c.length + _DERIVE_WINDOW]
    if "\n" in near:  # stay within the line of the figure
        before = claims.text.rfind("\n", 0, c.pos) + 1
        after = claims.text.find("\n", c.pos)
        near = claims.text[max(lo, before): after if after >= 0 else len(claims.text)]
    if not _DERIVE.search(near):
        return False
    # Linear in the answer length: the sorted list of candidate values is built once per answer,
    # each figure takes at most 30 of it, the result is memoised per value and at most
    # _MAX_DERIVATION_CHECKS figures are examined (a longer answer fails safe: unsupported).
    if "sorted" not in memo:
        stated = set(sup.amounts)
        counts: dict = {}
        for o in claims.figures:
            if o.value != 0 and o.value in stated:
                counts[o.value] = counts.get(o.value, 0) + 1
        memo["sorted"], memo["counts"] = sorted(counts), counts
        memo["checks"] = 0
    key = (c.value, c.value in memo["counts"] and memo["counts"][c.value] == 1)
    if key in memo:
        return memo[key]
    if memo["checks"] >= _MAX_DERIVATION_CHECKS:
        return False
    memo["checks"] += 1
    vals = memo["sorted"]
    parts = []
    for v in vals[: bisect.bisect_left(vals, c.value * 10) ]:
        if v == c.value and key[1]:  # a figure is not derived from itself
            continue
        parts.append(v)
        if len(parts) == 30:
            break
    ok = any(a + b == c.value or abs(a - b) == c.value for a, b in itertools.combinations(parts, 2)) \
        or any(a + b + d == c.value for a, b, d in itertools.combinations(parts, 3))
    memo[key] = ok
    return ok


def unsupported_values(answer_text: str, passages: list[str]) -> list[str]:
    """Figures, dates and times in `answer_text` that none of `passages` states (as a value)."""
    claims = claims_in_answer(answer_text)
    sup = collect_support(passages)
    missing: list[str] = []
    memo: dict = {}
    for alts in claims.dates:
        if not _date_supported(alts, sup.dates):
            missing.append(str(alts[0]))
    for t in claims.times:
        if t not in sup.times:
            missing.append(f"{t[0]:02d}:{t[1]:02d}")
    for c in claims.figures:
        if c.value in sup.plain or (c.unit and c.value in sup.converted.get(c.unit, ())):
            continue
        if _derivable(c, claims, sup, memo):
            continue
        missing.append(c.text or str(c.value))
    return missing
