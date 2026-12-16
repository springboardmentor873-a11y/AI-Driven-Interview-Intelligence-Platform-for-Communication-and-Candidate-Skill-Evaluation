import math
import re
from collections import Counter

STOPWORDS = {"a", "an", "the", "and", "or", "but", "if", "then", "so", "of", "to", "in", "on", "at", "for", "with", "by", "from", "as", "is", "are", "was", "were", "be", "been", "being", "it", "its", "this", "that", "these", "those", "i", "me", "my", "we", "our", "you", "your", "he", "she", "they", "them", "his", "her", "their", "what", "which", "who", "whom", "when", "where", "why", "how", "all", "any", "both", "each", "few", "more", "most", "other", "some", "such", "no", "nor", "not", "only", "own", "same", "than", "too", "very", "can", "will", "just", "do", "does", "did", "doing", "have", "has", "had", "having", "would", "should", "could", "about", "into", "over", "under", "again", "further", "once", "here", "there", "also", "up", "down", "out", "off", "am", "s", "t", "don"}

WORD_RE = re.compile(r"[a-zA-Z][a-zA-Z0-9+#.']*")


def words(text: str) -> list[str]:
    return [w.strip(".'").lower() for w in WORD_RE.findall(text or "") if w.strip(".'")]


def stem(word: str) -> str:
    w = word.lower()
    for suf in ("ations", "ation", "ingly", "ings", "ing", "edly", "ies", "ied", "ed", "es", "ly", "s"):
        if len(w) > len(suf) + 2 and w.endswith(suf):
            return w[: -len(suf)]
    return w


def content_stems(text: str) -> list[str]:
    return [stem(w) for w in words(text) if w not in STOPWORDS and len(w) > 1]


def cosine_similarity(a: str, b: str) -> float:
    ca, cb = Counter(content_stems(a)), Counter(content_stems(b))
    if not ca or not cb:
        return 0.0
    dot = sum(ca[k] * cb[k] for k in ca.keys() & cb.keys())
    na = math.sqrt(sum(v * v for v in ca.values()))
    nb = math.sqrt(sum(v * v for v in cb.values()))
    return dot / (na * nb) if na and nb else 0.0


def keyword_hits(text: str, keywords: list[str]) -> tuple[list[str], list[str]]:
    """Keywords may contain alternatives separated by '|' and may be multi-word."""
    stems = set(content_stems(text))
    lowered = " " + " ".join(words(text)) + " "
    hit: list[str] = []
    miss: list[str] = []
    for kw in keywords:
        alts = [a.strip().lower() for a in kw.split("|") if a.strip()]
        found = False
        for alt in alts:
            if " " in alt or any(c in alt for c in "+#."):
                if f" {alt} " in lowered or alt in lowered:
                    found = True
            elif stem(alt) in stems or alt in stems:
                found = True
            if found:
                break
        (hit if found else miss).append(alts[0] if alts else kw)
    return hit, miss


def count_phrases(text: str, phrases: list[str]) -> dict[str, int]:
    lowered = " " + " ".join(words(text)) + " "
    out = {}
    for p in phrases:
        n = lowered.count(f" {p} ")
        if n:
            out[p] = n
    return out


_UNITS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
    "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
    "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19,
}
_TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90}


def numbers_in(text: str) -> set[float]:
    """Extract numbers from digits and spoken words ('forty two', 'one thousand')."""
    found: set[float] = set()
    for m in re.findall(r"\d+(?:[.,]\d+)?", text or ""):
        try:
            found.add(float(m.replace(",", "")))
        except ValueError:
            pass
    toks = words(text)
    current, active = 0, False
    for t in toks + ["<end>"]:
        if t in _UNITS:
            current += _UNITS[t]
            active = True
        elif t in _TENS:
            current += _TENS[t]
            active = True
        elif t == "hundred" and active:
            current *= 100
        elif t == "thousand" and active:
            current *= 1000
        elif t == "and" and active:
            continue
        else:
            if active:
                found.add(float(current))
            current, active = 0, False
    return found


def clamp(v: float, lo: float = 0.0, hi: float = 100.0) -> float:
    return max(lo, min(hi, v))
