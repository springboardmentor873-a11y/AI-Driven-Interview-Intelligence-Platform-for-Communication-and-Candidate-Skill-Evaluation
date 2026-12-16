"""Evidence spans: every score and feedback point points at words in the transcript, with timestamps."""
from __future__ import annotations

import re
from difflib import SequenceMatcher

_NORM = re.compile(r"[^a-z0-9%+#.']+")


def norm(token: str) -> str:
    return _NORM.sub("", token.lower()).strip(".'")


class TextIndex:
    """Normalised token view of a word list, so phrases can be located and turned into spans."""

    def __init__(self, words: list[dict]):
        self.words = words
        self.tokens = [norm(w.get("w", "")) for w in words]
        self.joined = ""
        self.offsets: list[int] = []
        for t in self.tokens:
            self.offsets.append(len(self.joined))
            self.joined += t + " "

    def __len__(self) -> int:
        return len(self.words)

    def word_at_char(self, pos: int) -> int:
        lo, hi = 0, len(self.offsets) - 1
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if self.offsets[mid] <= pos:
                lo = mid
            else:
                hi = mid - 1
        return lo

    def find_all(self, phrase: str) -> list[tuple[int, int]]:
        target = " ".join(norm(t) for t in phrase.split() if norm(t))
        if not target or not self.tokens:
            return []
        out = []
        for m in re.finditer(r"(?<!\S)" + re.escape(target) + r"(?!\S)", self.joined):
            i0 = self.word_at_char(m.start())
            i1 = self.word_at_char(m.end() - 1)
            out.append((i0, i1))
        return out

    def regex_spans(self, pattern: str) -> list[tuple[int, int, str]]:
        out = []
        for m in re.finditer(pattern, self.joined):
            if not m.group(0).strip():
                continue
            out.append((self.word_at_char(m.start()), self.word_at_char(max(m.start(), m.end() - 2)), m.group(0).strip()))
        return out

    def locate_quote(self, quote: str, min_ratio: float = 0.8) -> tuple[int, int] | None:
        """Find a quote the model claims the candidate said. Exact first, then fuzzy over a sliding window."""
        q = [norm(t) for t in quote.split() if norm(t)]
        if len(q) < 2 or not self.tokens:
            return None
        exact = self.find_all(" ".join(q))
        if exact:
            return exact[0]
        n = len(q)
        best, best_i = 0.0, -1
        target = " ".join(q)
        for i in range(0, max(1, len(self.tokens) - n + 1)):
            r = SequenceMatcher(None, " ".join(self.tokens[i : i + n]), target).ratio()
            if r > best:
                best, best_i = r, i
        if best >= min_ratio and best_i >= 0:
            return best_i, min(len(self.tokens) - 1, best_i + n - 1)
        return None

    def span(self, i0: int, i1: int, pad: int = 0, max_words: int = 40) -> dict:
        i0 = max(0, i0 - pad)
        i1 = min(len(self.words) - 1, i1 + pad)
        if i1 - i0 + 1 > max_words:
            i1 = i0 + max_words - 1
        ws = self.words[i0 : i1 + 1]
        return {"start": ws[0]["start"], "end": ws[-1]["end"], "i0": i0, "i1": i1,
                "quote": " ".join(w["w"] for w in ws)}

    def sentence_spans(self) -> list[tuple[int, int]]:
        """Sentence-ish units: split on terminal punctuation, or on pauses over 0.8 s when unpunctuated."""
        out, start = [], 0
        for i, w in enumerate(self.words):
            raw = w.get("w", "")
            gap = (self.words[i + 1]["start"] - w["end"]) if i + 1 < len(self.words) else 0
            if raw.endswith((".", "?", "!")) or gap > 0.8 or i - start >= 30 or i == len(self.words) - 1:
                out.append((start, i))
                start = i + 1
        return out
