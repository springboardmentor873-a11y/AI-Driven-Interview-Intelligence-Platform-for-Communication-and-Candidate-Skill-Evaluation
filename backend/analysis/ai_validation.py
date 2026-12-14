"""Validation shared by Gemini's answer notes and assessment feedback."""

import re

_URL = re.compile(
    r'\b(?:[a-z][a-z0-9+.-]*://|www\.|mailto:|tel:|data:|javascript:)'
    r'|(?<![\w/])//(?=[\w\[])'
    r'|\b(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+(?:[a-z]{2,63}|xn--[a-z0-9-]+)\b'
    r'|(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.])',
    re.IGNORECASE,
)
_PERSONAL_JUDGMENT = re.compile(
    r'\b(?:hire|hired|hiring|personality|emotions?|dishonest|lazy|nervous|anxious|untrustworthy|'
    r'unsuitable\s+for\s+(?:the\s+)?(?:role|job)|reject\s+(?:the\s+)?candidate)\b',
    re.IGNORECASE,
)
_RUBRIC_MARKER = re.compile(r'\b(?:evaluation_rubric|expected_topics)\b|["\']criteria["\']\s*:', re.IGNORECASE)


def plain_text_list(values, limit, max_chars, *, evidence=False):
    if not isinstance(values, list) or len(values) > limit:
        return None
    cleaned = []
    for value in values:
        if not isinstance(value, str) or len(value) > max_chars:
            return None
        value = value.strip()
        if not value or not all(char.isprintable() or char in '\r\n\t' for char in value) or _URL.search(value):
            return None
        if not evidence and (_PERSONAL_JUDGMENT.search(value) or _RUBRIC_MARKER.search(value)):
            return None
        cleaned.append(value)
    return cleaned
