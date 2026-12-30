"""Names and titles: taking them apart, and comparing them."""

import html
import re
import unicodedata
from difflib import SequenceMatcher

from modules.references.schemas import Author

PARTICLES = {
    *("van", "von", "der", "den", "de", "del", "della", "di", "da", "dos", "du", "la", "le", "ten"),
    *("ter", "bin", "ibn", "el", "al"),
}
SUFFIX = re.compile(r"^(jr|sr|ii|iii|iv|2nd|3rd)\.?$", re.I)
_TAG = re.compile(r"</?[a-z][^<>]*>", re.I)
_NOTICE = re.compile(r"^\s*\[?(retracted|withdrawn|removed)( article)?\]?\s*:\s*", re.I)
_ROMAN = re.compile(r"^(?=[ivx])(x{0,3})(ix|iv|v?i{0,3})$")
_GROUP = re.compile(
    r"\b(organi[sz]ation|ministry|university|institute|bureau|department|council|commission|"
    r"committee|agency|association|programme|program|collaborat\w+|consortium|group|network|"
    r"foundation|centre|center|society|unicef|unaids|undp|who|usaid|world bank)\b",
    re.I,
)
_SMALL = {"the", "a", "an", "of", "and", "for", "in", "on", "de", "des", "du", "la"}


def clean(text: str | None) -> str:
    """Suppliers send titles with web marks in them, and some mark a retraction in the title."""
    return " ".join(_NOTICE.sub("", _TAG.sub("", html.unescape(text or ""))).split())


def marked(title: str | None) -> bool:
    """The title itself says that the work was taken back."""
    return bool(_NOTICE.match(_TAG.sub("", html.unescape(title or ""))))


def words(text: str) -> list[str]:
    """For comparing: without accents, capitals or marks."""
    text = unicodedata.normalize("NFKD", text.replace("&", " and ").replace("\u00df", "ss"))
    text = "".join(c for c in text if not unicodedata.combining(c)).lower()
    return re.findall(r"\w+", re.sub("['\u2018\u2019\u02bc]", "", text))


def close(one: str, two: str) -> bool:
    """Near enough to be the same title with a slip in it. Another number, such as another year or
    part, is another work, and so is a "not" too many."""
    a, b = words(one), words(two)
    if not a or not b:
        return False
    if a == b:
        return True
    telling = [[w for w in some if w.isdigit() or _ROMAN.match(w) or _denies(w)] for some in (a, b)]
    if telling[0] != telling[1]:
        return False
    return SequenceMatcher(None, " ".join(a), " ".join(b), autojunk=False).ratio() >= 0.92


def _denies(word: str) -> bool:
    return word in {"not", "no", "non", "without", "never"}


def same_journal(one: str, two: str) -> bool:
    """Also between a journal and its short name, such as N Engl J Med."""
    a, b = ([w for w in words(some) if w not in _SMALL] for some in (one, two))
    if a == b:
        return bool(a)
    short, long = sorted((a, b), key=lambda some: len("".join(some)))
    if len(short) == 1 and len(long) > 2:
        return short[0] == "".join(w[0] for w in long)
    return (
        len(short) == len(long)
        and len(short) > 1
        and all(s[0] == w[0] and _inside(s, w) for s, w in zip(short, long, strict=True))
    )


def _inside(short: str, long: str) -> bool:
    letters = iter(long)
    return all(letter in letters for letter in short)


def split(name: str, organisation: bool = False) -> Author:
    """A name in one line, such as Heather A. Piwowar. The family name is a guess."""
    if organisation or _GROUP.search(name):
        return Author(family=name, organisation=True)
    if "," in name:
        family, _, given = name.partition(",")
        if family.strip() and given.strip():
            return Author(family=family.strip(), given=given.strip(), unsure=True)
    parts = name.replace(",", " ").split()
    suffix = parts.pop() if len(parts) > 2 and SUFFIX.match(parts[-1]) else ""
    start = len(parts) - 1
    while start > 1 and parts[start - 1].lower() in PARTICLES:
        start -= 1
    if start < 1:
        return Author(family=" ".join(parts), suffix=suffix, unsure=True)
    family, given = " ".join(parts[start:]), " ".join(parts[:start])
    return Author(family=family, given=given, suffix=suffix, unsure=True)


def same_person(yours: Author, theirs: Author) -> bool:
    a, b = words(yours.family), words(theirs.family)
    if not a or not b:
        return False
    if a != b:
        # A guess at where the family name starts may be wrong, but the whole name still ends so.
        whole = words(theirs.whole)
        if not theirs.unsure or whole[-len(a) :] != a:
            return False
    first, other = words(yours.given), words(theirs.given)
    return not first or not other or first[0][0] == other[0][0]
