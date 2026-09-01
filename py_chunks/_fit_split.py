"""Splitting floors for ``fit_tokens`` — the parts below whitespace.

The original ladder was paragraph -> sentence -> ``str.split()``. For text with
no whitespace — CJK prose, long URLs, base64, minified code — ``str.split()``
returns the whole run as one piece, so ``oversize="split"`` silently emitted it
OVER BUDGET: 440 tokens of Japanese came back as one 440-token "chunk" against
a budget of 128, with no warning (the gap review's G-A). This module is the
floor that cannot fail: a character-level split, sized by bisection against
the caller's own counter, that always makes progress.
"""

from __future__ import annotations

from typing import Callable

TokenCounter = Callable[[str], int]


def char_split(text: str, counter: TokenCounter, budget: int) -> list[str]:
    """Split ``text`` into pieces of at most ``budget`` tokens, by characters.

    Bisects for the longest prefix that fits, so the number of counter calls is
    O(parts x log len) rather than O(len). Cuts are at code points (never mid
    UTF-8 sequence); a grapheme cluster can split — the price any
    character-level floor pays for an unconditional guarantee.

    Always advances at least one character, so a pathological counter that
    prices a single character above the whole budget yields one-char pieces
    rather than a hang — over budget, but only where NO split could fit, which
    the caller surfaces via ``oversize`` semantics rather than silence.
    """
    parts: list[str] = []
    rest = text
    while rest:
        if counter(rest) <= budget:
            parts.append(rest)
            break
        # Gallop for an upper bound first: probing ``rest[:mid]`` costs a
        # tokenisation of ``mid`` characters, so starting the bisection at
        # ``len(rest)`` makes the first probes tokenise the whole remainder.
        # Doubling out from ``budget`` keeps every probe within ~2x the cut.
        hi = min(max(budget, 16), len(rest) - 1)
        while hi < len(rest) - 1 and counter(rest[:hi]) <= budget:
            hi = min(hi * 2, len(rest) - 1)
        lo = 1
        best = 1
        while lo <= hi:
            mid = (lo + hi) // 2
            if counter(rest[:mid]) <= budget:
                best = mid
                lo = mid + 1
            else:
                hi = mid - 1
        parts.append(rest[:best])
        rest = rest[best:]
    return parts


def tail_tokens(text: str, counter: TokenCounter, want: int) -> str:
    """The shortest suffix of ``text`` carrying at least ``want`` tokens
    (bounded by the whole text). Bisected on the suffix length."""
    if want <= 0 or not text:
        return ""
    if counter(text) <= want:
        return text
    lo, hi = 1, len(text)
    best = len(text)
    while lo <= hi:
        mid = (lo + hi) // 2
        if counter(text[len(text) - mid :]) >= want:
            best = mid
            hi = mid - 1
        else:
            lo = mid + 1
    return text[len(text) - best :]


def with_overlap(
    parts: list[str], counter: TokenCounter, budget: int, overlap: int
) -> list[str]:
    """Prepend each part (after the first) with the previous part's tail.

    Overlap must never break the budget guarantee — tokenisation is not
    additive across a join, so this is enforced by construction plus
    verification: the tail is trimmed until the combined part fits ``budget``.
    """
    if overlap <= 0 or len(parts) < 2:
        return parts
    out = [parts[0]]
    for prev, part in zip(parts, parts[1:]):
        tail = tail_tokens(prev, counter, overlap)
        combined = tail + part
        while tail and counter(combined) > budget:
            tail = tail[1:]
            combined = tail + part
        out.append(combined)
    return out
