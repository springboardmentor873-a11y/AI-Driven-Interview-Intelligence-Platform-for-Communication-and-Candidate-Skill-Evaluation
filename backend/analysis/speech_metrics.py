"""Deterministic text and timing measurements for a single answer."""

import re
from math import isfinite
from unicodedata import category, normalize

from .scoring_config import FILLER_PHRASES

_FILLER_PATTERNS = tuple((phrase, phrase.split()) for phrase in FILLER_PHRASES)
_FILLER_PAUSE = re.compile(r'[,;:!?.—–]')
_FILLER_PAUSE_AFTER = re.compile(r'\s*[,;:!?.—–]')
_SENTENCE_BREAK = re.compile(r'[!?\r\n]+|(?<!\d)\.|\.(?!\d)')
_TOPIC_CONNECTIVES = frozenset(
    'a an and as at for from in is of on or per the to vs with'.split()
)


def _word_spans(text):
    """Find Unicode words, keeping apostrophes inside contractions."""
    start = None
    for index, character in enumerate(text):
        kind = category(character)[0]
        if start is None:
            if kind in 'LN':
                start = index
        elif kind not in 'LNM':
            if character in "'’" and index + 1 < len(text) and category(text[index + 1])[0] in 'LNM':
                continue
            yield start, index
            start = None
    if start is not None:
        yield start, len(text)


def _normalise_word(word):
    return normalize('NFC', word).replace('’', "'").casefold()


def word_count(text):
    return sum(1 for _ in _word_spans(text))


def words_per_minute(text, speaking_seconds=None, duration_seconds=None):
    """Use the server's elapsed time when the browser reported no speaking time."""
    seconds = duration_seconds if speaking_seconds is None else speaking_seconds
    if seconds is None or not isfinite(seconds) or seconds <= 0:
        return None
    return word_count(text) / seconds * 60


def filler_words(text):
    """Return each filler occurrence in order, counting a phrase as one filler.

    As in the live counter, "like" needs a punctuation pause on both sides.
    It can also start the answer if followed by a punctuation pause. This keeps
    ordinary uses such as "I like Python" and "it looks like rain" out.
    """
    spans = list(_word_spans(text))
    words = [text[start:end].lower() for start, end in spans]
    matches = []
    index = 0
    while index < len(words):
        for phrase, pattern in _FILLER_PATTERNS:
            if words[index] != pattern[0] or words[index:index + len(pattern)] != pattern:
                continue
            if phrase == 'like':
                start, end = spans[index]
                if index and not _FILLER_PAUSE.search(text, spans[index - 1][1], start):
                    continue
                if not _FILLER_PAUSE_AFTER.match(text, end):
                    continue
            matches.append(phrase)
            index += len(pattern)
            break
        else:
            index += 1
    return matches


def filler_rate(text):
    """Filler occurrences per 100 words."""
    words = word_count(text)
    return len(filler_words(text)) / words * 100 if words else 0.0


def sentence_count(text):
    """Count nonempty fragments separated by sentence punctuation or line breaks."""
    return sum(1 for fragment in _SENTENCE_BREAK.split(text) if next(_word_spans(fragment), None) is not None)


def average_sentence_length(text):
    """Mean words per sentence, including a final fragment without punctuation."""
    sentences = sentence_count(text)
    return word_count(text) / sentences if sentences else 0.0


def normalised_words(text):
    return [_normalise_word(text[start:end]) for start, end in _word_spans(text)]


def vocabulary_variety(text):
    """Return the share of words that are distinct, on a scale from 0 to 1."""
    words = normalised_words(text)
    return len(set(words)) / len(words) if words else 0.0


def _topic_keyword(word):
    word = _normalise_word(word).removesuffix("'s")
    # Match a few common English plurals without using a language model.
    if len(word) > 4 and word.endswith('ies'):
        return word[:-3] + 'y'
    if word.endswith(('ches', 'shes', 'sses', 'xes', 'zzes')):
        return word[:-2]
    if len(word) > 3 and word.endswith('s') and not word.endswith(('ss', 'us', 'sis', 'xis')):
        return word[:-1]
    return word


def _topic_keywords(text):
    words = (_topic_keyword(text[start:end]) for start, end in _word_spans(text))
    return {word for word in words if word not in _TOPIC_CONNECTIVES}


def topic_coverage(text, expected_topics):
    """Match every keyword in a topic anywhere in the answer, as whole words."""
    answer_words = _topic_keywords(text)
    covered, missing = [], []
    for topic in expected_topics:
        keywords = _topic_keywords(topic)
        if keywords and keywords <= answer_words:
            covered.append(topic)
        else:
            missing.append(topic)
    return {'covered_topics': covered, 'missing_topics': missing}
