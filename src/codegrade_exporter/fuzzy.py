"""Fuzzy search over names, ignoring case and accents."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable, Iterable, Sequence
from functools import lru_cache

_STOPWORDS = {"of", "the", "and", "for", "at", "in", "de", "la", "van", "di"}
_LETTERS = str.maketrans({"ø": "o", "æ": "a", "œ": "o", "ł": "l", "đ": "d", "ı": "i", "ß": "s"})


@lru_cache(maxsize=16384)
def fold(text: str) -> str:
    """Lowercase and strip accents, keeping one output character per input character."""
    text = text.translate(_LETTERS)
    return "".join(unicodedata.normalize("NFKD", c)[0].lower()[0] for c in text).translate(_LETTERS)


@lru_cache(maxsize=16384)
def _words(folded: str) -> tuple[str, ...]:
    return tuple(re.findall(r"\w+", folded))


@lru_cache(maxsize=16384)
def _initials(folded: str) -> tuple[str, str]:
    words = _words(folded)
    return (
        "".join(w[0] for w in words),
        "".join(w[0] for w in words if w not in _STOPWORDS),
    )


def _score_token(token: str, text: str) -> int:
    words = _words(text)
    if token in words:
        return 100
    if len(token) > 1 and token in _initials(text):
        return 95
    if any(w.startswith(token) for w in words):
        return 80
    if len(token) > 1 and any(i.startswith(token) for i in _initials(text)):
        return 65
    if token in text:
        return 50
    return 0


def _edit_distance(a: str, b: str) -> int:
    """Edit distance where swapping two adjacent letters counts as one edit."""
    before: list[int] = []
    previous = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        current = [i]
        for j, cb in enumerate(b, 1):
            cost = min(previous[j] + 1, current[-1] + 1, previous[j - 1] + (ca != cb))
            if i > 1 and j > 1 and ca == b[j - 2] and a[i - 2] == cb:
                cost = min(cost, before[j - 2] + 1)
            current.append(cost)
        before, previous = previous, current
    return previous[-1]


def _is_abbreviation(token: str, word: str) -> bool:
    """Whether the letters of token appear in word in order, with the same first letter."""
    if word[0] != token[0]:
        return False
    letters = iter(word)
    return all(c in letters for c in token)


def _score_token_loosely(token: str, text: str) -> int:
    exact = _score_token(token, text)
    if exact or len(token) < 3:
        return exact
    allowed = 0 if len(token) < 4 else 1 if len(token) < 8 else 2
    best = 0
    for word in _words(text):
        if allowed:
            # Compare with the start of the word too, so typos match while still typing.
            candidates = {word, word[: len(token)]}
            for candidate in candidates:
                if abs(len(candidate) - len(token)) <= allowed:
                    distance = _edit_distance(token, candidate)
                    if distance <= allowed:
                        best = max(best, 45 - 10 * distance)
        if best < 15 and _is_abbreviation(token, word):
            best = 15
    return best


def _score(
    query: str,
    texts: Sequence[str],
    score_token: Callable[[str, str], int],
) -> float:
    name = texts[0]
    total = 0.0
    for token in _words(query):
        # Aliases rank just below an equally good match on the name itself.
        score = max(
            score_token(token, text) - (3 if i and text else 0) for i, text in enumerate(texts)
        )
        if score <= 0:
            return 0
        total += score
    if name == query:
        total += 200
    elif name.startswith(query):
        total += 40
    return total - min(len(name), 100) / 100


def search[T](
    query: str,
    items: Iterable[T],
    texts: Callable[[T], Sequence[str]],
) -> list[T]:
    """Return matching items, best first.

    ``texts`` gives the name of an item followed by any aliases. Every word in the query has
    to match. Typos and skipped letters are only considered when nothing matches directly.
    """
    items = list(items)
    query = fold(query.strip())
    if not _words(query):
        return items
    folded = [[fold(text) for text in texts(item)] for item in items]
    for score_token in (_score_token, _score_token_loosely):
        scored = [
            (score, i)
            for i, item_texts in enumerate(folded)
            if (score := _score(query, item_texts, score_token)) > 0
        ]
        if scored:
            scored.sort(key=lambda pair: (-pair[0], pair[1]))
            return [items[i] for _, i in scored]
    return []


def match_positions(query: str, label: str) -> set[int]:
    """Indexes of the characters in label that the query matched literally."""
    folded = fold(label)
    positions: set[int] = set()
    for token in _words(fold(query)):
        match = re.search(rf"\b{re.escape(token)}", folded)
        start = match.start() if match else folded.find(token)
        if start >= 0:
            positions.update(range(start, start + len(token)))
    return positions
