"""Splitting for ``fit_tokens``: atoms, the character floor and overlap.

Everything here works on spans of the chunk's own text, so a part is always a
slice of the source: whatever whitespace stood between two kept pieces stays.

The original ladder was paragraph -> sentence -> ``str.split()``. For text with
no whitespace — CJK prose, long URLs, base64, minified code — ``str.split()``
returns the whole run as one piece, so ``oversize="split"`` silently emitted it
OVER BUDGET: 440 tokens of Japanese came back as one 440-token "chunk" against
a budget of 128, with no warning (the gap review's G-A). This module is the
floor that cannot fail: a character-level split, sized by bisection against
the caller's own counter, that always makes progress.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Callable, NamedTuple

TokenCounter = Callable[[str], int]

# Spelled out so that Python and JavaScript agree on what whitespace is.
_SP = r"[\t-\r\x1c-\x20\x85\xa0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]"
_SPACE = re.compile(_SP)
_SPACES = "".join(c for c in map(chr, range(0x3001)) if _SPACE.match(c))
_SEPARATORS = {
    "paragraph": re.compile(rf"\n{_SP}*\n"),
    "sentence": re.compile(rf"(?<=[.!?]){_SP}+"),
    "hard": re.compile(rf"{_SP}+"),
}
# Scripts written without spaces: Thai to Khmer, CJK, kana, fullwidth forms.
_NO_SPACE = re.compile(
    r"[\u0e00-\u0eff\u1000-\u109f\u1780-\u17ff\u2e80-\u9fff\uf900-\ufaff"
    r"\uff00-\uff9f\U00020000-\U0003ffff]"
)
# Code points that extend the one before them without being a combining mark.
_EXTENDERS = re.compile(r"[\u200c\u200d\uff9e\uff9f\U0001f3fb-\U0001f3ff\U000e0020-\U000e007f]")
_REGIONAL = re.compile(r"[\U0001f1e6-\U0001f1ff]")

_FENCE = re.compile(r" {0,3}(`{3,}(?=[^`]*$)|~{3,})")
# One way to match each space, so a hostile line cannot make it backtrack.
_DELIMITER = re.compile(r"[ \t]*(\|[ \t]*)?:?-+:?[ \t]*(\|[ \t]*:?-+:?[ \t]*)*(\|[ \t]*)?")


class Atom(NamedTuple):
    """A span of the chunk that is not cut further while it fits.

    ``pre`` / ``suf`` are what a part must add when it starts / ends here:
    a table's header rows, or a code block's fence lines.
    """

    start: int
    end: int
    pre: str = ""
    suf: str = ""


def render(text: str, run: list[Atom]) -> str:
    """The part made of consecutive atoms."""
    return run[0].pre + text[run[0].start : run[-1].end] + run[-1].suf


def text_atoms(
    text: str, start: int, end: int, how: str, pre: str = "", suf: str = ""
) -> list[Atom]:
    """The pieces of ``text[start:end]`` between the separators of ``how``."""
    cuts = [start]
    for m in _SEPARATORS[how].finditer(text, start, end):
        cuts += m.span()
    cuts.append(end)
    out = []
    for a, b in zip(cuts[::2], cuts[1::2]):
        piece = text[a:b].lstrip(_SPACES)
        a, b = b - len(piece), b - len(piece) + len(piece.rstrip(_SPACES))
        if a < b:
            out.append(Atom(a, b, pre, suf))
    return out


def _lines(text: str) -> list[tuple[int, int]]:
    out, pos = [], 0
    for line in text.split("\n"):
        out.append((pos, pos + len(line.rstrip("\r"))))
        pos += len(line) + 1
    while out and out[-1][0] == out[-1][1]:
        out.pop()
    return out


def _block(text: str, lines: list, i: int) -> tuple | None:
    """The table or fenced block opening at line ``i``, as
    ``(first repeated-context line, body lines, closing suffix, next line)``."""
    line = text[slice(*lines[i])]
    fence = _FENCE.match(line)
    if fence:
        mark = fence.group(1)
        closing = re.compile(rf" {{0,3}}{mark[0]}{{{len(mark)},}}[ \t]*")
        for j in range(i + 1, len(lines)):
            if closing.fullmatch(text, *lines[j]):
                return i + 1, j, "\n" + text[slice(*lines[j])], j + 1
        return i + 1, len(lines), "\n" + mark, len(lines)
    if "|" in line and i + 1 < len(lines):
        rule = text[slice(*lines[i + 1])]
        if "|" in rule and _DELIMITER.fullmatch(rule):
            j = i + 2
            while j < len(lines) and "|" in text[slice(*lines[j])]:
                j += 1
            return i + 2, j, "", j
    return None


def atoms(text: str, how: str, counter: TokenCounter, budget: int) -> list[Atom]:
    """``text`` as atoms: table rows and code lines inside their blocks, pieces
    of prose (per ``how``) everywhere else."""
    lines = _lines(text)
    out: list[Atom] = []
    prose, i = 0, 0
    while i < len(lines):
        block = _block(text, lines, i)
        if block is None or block[0] >= block[1]:  # no body: ordinary text
            i = i + 1 if block is None else block[3]
            continue
        body, stop, suf, after = block
        out += text_atoms(text, prose, lines[i][0], how)
        pre = text[lines[i][0] : lines[body][0]]
        # Context that would take most of every part is not repeated; its lines
        # are then split like any others, so no text is lost.
        if counter(pre + suf) <= budget // 2:
            out += [Atom(a, b, pre, suf) for a, b in lines[body:stop]]
        else:
            out += [Atom(a, b) for a, b in lines[i:after] if a < b]
        prose = lines[after - 1][1]
        i = after
    out += text_atoms(text, prose, len(text), how)
    return out or [Atom(0, len(text))]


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
        # Gallop for an upper bound first: probing ``rest[:mid]`` costs a
        # tokenisation of ``mid`` characters, so both a whole-remainder
        # "does it fit?" check and a bisection started at ``len(rest)`` would
        # tokenise the full remainder on every iteration — O(parts x len),
        # measured at 740s vs 4s on a 180k-char run under a pure-JS
        # tokenizer's twin of this code. Doubling out from ``budget`` keeps
        # every probe within ~2x the final cut, and the gallop itself proves
        # the tail fits when it reaches the end under budget.
        hi = min(max(budget, 16), len(rest))
        while hi < len(rest) and counter(rest[:hi]) <= budget:
            hi = min(hi * 2, len(rest))
        if hi == len(rest) and counter(rest) <= budget:
            parts.append(rest)
            break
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


def _starts_word(text: str, i: int, anywhere: bool) -> bool:
    """Whether an overlap tail may begin at ``text[i]``."""
    char = text[i]
    if char in _SPACES:
        return False
    if i == 0:
        return True
    prev = text[i - 1]
    if prev not in _SPACES and not anywhere:
        if (prev.isascii() and char.isascii()) or not _NO_SPACE.search(prev + char):
            return False
    return not (
        unicodedata.category(char)[0] == "M"
        or _EXTENDERS.match(char)
        or prev == "\u200d"
        or (_REGIONAL.match(char) and _REGIONAL.match(prev))
    )


def _first(lo: int, hi: int, test: Callable[[int], bool]) -> int:
    """The first index in ``[lo, hi)`` passing a monotonic ``test``, else ``hi``."""
    while lo < hi:
        mid = (lo + hi) // 2
        if test(mid):
            hi = mid
        else:
            lo = mid + 1
    return lo


def _tail_starts(text: str, run: list[Atom], anywhere: bool, lo: int, hi: int, step: int):
    """Where in ``text[lo:hi + 1]`` a tail of ``run`` may begin, as
    ``(index, pre)``, forwards (``step`` 1) or backwards (-1)."""
    for atom in run[::step]:
        last = min(atom.end - 1, hi)
        if atom.pre:  # a line of a table or code block: whole lines only
            if lo <= atom.start <= last:
                yield atom.start, atom.pre
        else:
            for i in range(max(atom.start, lo), last + 1)[::step]:
                if _starts_word(text, i, anywhere):
                    yield i, ""


def _reach(text: str, start: int, stop: int, counter: TokenCounter, want: int) -> int:
    """The last index whose suffix ``text[i:stop]`` carries ``want`` tokens,
    else ``start``. Gallops from the end, so long parts are not re-counted."""
    step = max(want, 16)
    while stop - step > start and counter(text[stop - step : stop]) < want:
        step *= 2
    lo = max(stop - step, start)
    return max(_first(lo, stop, lambda i: counter(text[i:stop]) < want) - 1, start)


def _overlapped(  # pylint: disable=too-many-arguments,too-many-positional-arguments
    text: str,
    prev: list[Atom],
    run: list[Atom],
    counter: TokenCounter,
    budget: int,
    overlap: int,
    anywhere: bool,
) -> str:
    """``run`` as a part that starts inside ``prev``, or alone if nothing fits."""
    reach = _reach(text, prev[0].start, prev[-1].end, counter, overlap)
    longest = next(_tail_starts(text, prev, anywhere, 0, reach, -1), (reach, ""))[0]
    near = len(prev) - 1
    while near and prev[near].start > longest:
        near -= 1
    starts = list(_tail_starts(text, prev[near:], anywhere, longest, prev[-1].end, 1))

    def part(k: int) -> str:
        return starts[k][1] + text[starts[k][0] : run[-1].end] + run[-1].suf

    k = _first(0, len(starts), lambda i: counter(part(i)) <= budget)
    if k < len(starts) and counter(part(k)) <= budget:
        return part(k)
    return render(text, run)


def with_overlap(
    text: str, runs: list[list[Atom]], counter: TokenCounter, budget: int, overlap: int
) -> list[str]:
    """Render the parts, each (after the first) reaching back into the one before.

    A part is a slice of the source, so the tail keeps the separator that stood
    there. The tail starts at a word (any character in text with no spaces) or,
    inside a table or code block, at a line. It carries at least ``overlap``
    tokens where the previous part has them, less if ``budget`` demands.
    """
    anywhere = not _SPACE.search(text)
    return [render(text, runs[0])] + [
        _overlapped(text, prev, run, counter, budget, overlap, anywhere)
        for prev, run in zip(runs, runs[1:])
    ]
