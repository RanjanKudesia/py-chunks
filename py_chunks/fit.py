"""Fit chunks to a token budget — the binding-level layer over the engine.

Why this lives in Python and not in the engine
----------------------------------------------
Token counting is tokenizer- and language-specific: tiktoken here, something
else in JS. Putting a token budget in ``rs-chunks`` would mean either vendoring
one tokenizer (wrong for everybody using a different embedding model) or calling
back into the host language (which breaks the byte-identical parity guarantee
that is the product's whole point). Characters are parity-safe; tokens are not.

So the engine keeps producing byte-identical, structure-aware chunks, and this
module re-fits them to *your* tokenizer. It is **deliberately parity-exempt**:
output depends on the counter you pass, so it is not part of the cross-SDK
byte-identical contract, and it says so here rather than pretending otherwise.

What it buys you
----------------
Pure-text chunkers can promise "0 chunks over budget" because they only
ever see a ``str``. Running
this over ``get_chunks()`` output gives the same guarantee on all 36 formats,
while keeping ``content_type`` and ``metadata`` — including the repeated table
headers that make a retrieved row interpretable.

    >>> import py_chunks, tiktoken
    >>> enc = tiktoken.get_encoding("cl100k_base")
    >>> chunks = py_chunks.get_chunks("report.pdf")
    >>> fitted = py_chunks.fit_tokens(chunks, lambda s: len(enc.encode(s)), 512)

Every knob defaults to preserving what the engine gave you, so calling it with
just a counter and a budget only ever *splits* what is over budget.
"""

from __future__ import annotations

from typing import Any, Callable, Iterable, Literal

from ._fit_split import Atom, atoms, char_split, render, text_atoms, with_overlap
from .tokens import coerce_counter

__all__ = ["fit_tokens"]

TokenCounter = Callable[[str], int]

_SPLITS = ("sentence", "paragraph", "hard")
_MERGES = ("forward", "none")
_MERGE_METADATAS = ("first", "union")
_OVERSIZES = ("split", "keep", "error")


def _check_enum(name: str, value: str, allowed: tuple[str, ...]) -> None:
    """Reject an unrecognised option instead of silently falling through.

    A typo like ``split="sentances"`` would otherwise quietly select the hard
    whitespace split — a different chunking strategy, applied without complaint.
    ``js-chunks`` validates the same four options the same way.
    """
    if value not in allowed:
        options = ", ".join(repr(v) for v in allowed)
        raise ValueError(f"{name} must be one of {options}, got {value!r}")


def _pack(text: str, pieces: list[Atom], counter: TokenCounter, budget: int) -> list[list[Atom]]:
    """Greedily pack consecutive atoms into runs that fit `budget`."""
    out: list[list[Atom]] = []
    cur: list[Atom] = []
    for piece in pieces:
        if cur and counter(render(text, [cur[0], piece])) > budget:
            out.append(cur)
            cur = [piece]
        else:
            cur.append(piece)
    if cur:
        out.append(cur)
    return out


def _wrapped(counter: TokenCounter, pre: str, suf: str) -> TokenCounter:
    """`counter` for a fragment that will be emitted between `pre` and `suf`."""
    return lambda piece: counter(pre + piece + suf)


def _split_parts(
    text: str, counter: TokenCounter, budget: int, split: str, overlap_tokens: int
) -> list[str]:
    """Cut one over-budget text into parts of at most `budget` tokens."""
    # When parts will carry an overlap prefix, they must be built against a
    # reduced budget so the combined part still fits the caller's.
    fit_budget = budget - overlap_tokens
    runs: list[list[Atom]] = []
    for run in _pack(text, atoms(text, split, counter, fit_budget), counter, fit_budget):
        if counter(render(text, run)) <= fit_budget:
            runs.append(run)
            continue
        # A single atom can still exceed the budget (one very long sentence, or
        # table row). Fall back to words, and below whitespace to a
        # character-level bisection: CJK, URLs and base64 have no words to cut.
        big = run[0]
        words = text_atoms(text, big.start, big.end, "hard", big.pre, big.suf) or [big]
        for hard in _pack(text, words, counter, fit_budget):
            if counter(render(text, hard)) <= fit_budget:
                runs.append(hard)
                continue
            pos, end, pre, suf = hard[0]
            for part in char_split(text[pos:end], _wrapped(counter, pre, suf), fit_budget):
                runs.append([Atom(pos, pos + len(part), pre, suf)])
                pos += len(part)
    if overlap_tokens:
        return with_overlap(text, runs, counter, budget, overlap_tokens)
    return [render(text, run) for run in runs]


def _merge_meta(a: dict, b: dict, how: str) -> dict:
    """Combine two chunks' metadata.

    ``"first"`` keeps the leading chunk's values — never invents one. ``"union"``
    collects differing scalars into a list so a chunk spanning two pages reports
    both rather than silently claiming one, which would be a fabricated value.

    ``blocks`` says which ``get_json`` blocks the text came from, so a merged
    chunk names both sides' either way, ascending and without repeats. Likewise
    ``page_end`` always names the last page the text reaches.
    """
    merged = dict(a)
    sides = [m["blocks"] for m in (a, b) if isinstance(m.get("blocks"), list)]
    if sides:
        merged["blocks"] = sorted({i for ids in sides for i in ids if type(i) is int})  # pylint: disable=unidiomatic-typecheck
    if how == "first":
        ends = [m.get("page_end") or m.get("page_number") for m in (a, b)]
        if all(isinstance(e, int) for e in ends) and ends[1] > ends[0]:
            merged["page_end"] = ends[1]
        return merged
    for k, v in b.items():
        if k == "blocks":
            continue
        if k not in merged:
            merged[k] = v
        elif merged[k] != v:
            cur = merged[k] if isinstance(merged[k], list) else [merged[k]]
            merged[k] = cur + (v if isinstance(v, list) else [v])
    return merged


def fit_tokens(  # pylint: disable=too-many-arguments,too-many-positional-arguments
    chunks: Iterable[dict],
    counter: TokenCounter | Any,
    budget: int,
    *,
    overlap: int | float = 0,
    tokenizer_kwargs: dict | None = None,
    min_tokens: int = 0,
    merge: Literal["forward", "none"] = "forward",
    split: Literal["sentence", "paragraph", "hard"] = "sentence",
    merge_metadata: Literal["first", "union"] = "first",
    oversize: Literal["split", "keep", "error"] = "split",
    respect_boundaries: bool = True,
    boundary_keys: tuple[str, ...] = ("section_heading", "page_number", "sheet_name"),
) -> list[dict]:
    """Re-fit engine chunks to a token budget.

    Args:
        chunks: output of ``get_chunks`` (or any ``{content, content_type,
            metadata}`` sequence).
        counter: a ``str -> int`` callable — or a tiktoken ``Encoding``, a
            HuggingFace tokenizer, or a model/encoding name string
            (``"cl100k_base"``, ``"gpt-4"``, a HF id); anything non-callable is
            coerced via :func:`py_chunks.tokens.coerce_counter`.
        budget: maximum tokens per returned chunk. Holds for EVERY returned
            chunk, including whitespace-free text (CJK prose, URLs, base64):
            the split ladder bottoms out at a character-level bisection, so
            ``oversize="split"`` can no longer silently emit an indivisible
            run over budget.
        overlap: tokens shared between consecutive PARTS OF A SPLIT CHUNK —
            a token count (``int``, or a whole float >= 1) or a fraction
            ``0 < f < 1`` of `budget`.
            Deliberately scoped to within one engine chunk: overlapping across
            two chunks would smear their metadata and structural boundaries.
            The repeated tail starts at a word boundary (any character in
            text with no spaces, a whole line inside a table or code block)
            and keeps the separator that stood in the source. Overlapped parts
            still respect `budget`, by construction and verification.
        tokenizer_kwargs: forwarded to the tokenizer's ``encode`` when
            `counter` is coerced (e.g. ``{"add_special_tokens": False}``,
            which is already the HuggingFace default here).
        min_tokens: merge chunks below this into the next one. ``0`` disables.
        merge: ``"forward"`` joins an undersized chunk into the one after it;
            ``"none"`` leaves short chunks alone.
        split: where to break a chunk that exceeds `budget`. Markdown pipe
            tables are always cut at rows, repeating the header in every part,
            and fenced code at line ends, each part fenced. Whitespace between
            pieces that stay together is kept as written.
        merge_metadata: ``"first"`` or ``"union"`` — see :func:`_merge_meta`.
        oversize: what to do when a single indivisible piece still exceeds
            `budget` — ``"split"`` cuts it hard, ``"keep"`` emits it whole,
            ``"error"`` raises naming the chunk.
        respect_boundaries: never merge across a change in `boundary_keys`.
            This is on by default because merging across a section or page makes
            the resulting chunk's metadata a lie, and because table-header
            repetition — the library's biggest measured retrieval advantage — is
            exactly what careless merging destroys.
        boundary_keys: metadata keys treated as structural boundaries.

    Returns:
        A new list. Inputs are not mutated.
    """
    counter = coerce_counter(counter, tokenizer_kwargs)
    _validate(counter, budget, min_tokens, merge, split, merge_metadata, oversize)
    overlap_tokens = _resolve_overlap(overlap, budget)

    items = [dict(c) for c in chunks]
    if not items:
        return []

    # ---- pass 1: merge undersized chunks forward -------------------------
    if merge == "forward" and min_tokens > 0:
        merged = _merge_forward(
            items,
            counter,
            budget,
            min_tokens=min_tokens,
            merge_metadata=merge_metadata,
            respect_boundaries=respect_boundaries,
            boundary_keys=boundary_keys,
        )
    else:
        merged = items

    # ---- pass 2: split whatever is over budget ---------------------------
    out: list[dict] = []
    for c in merged:
        out.extend(_refit_one(c, counter, budget, split, oversize, overlap_tokens))
    return out


def _resolve_overlap(overlap: int | float, budget: int) -> int:
    """A token count, or a fraction of the budget; always < budget.

    A whole float >= 1 is a count, as in ``js-chunks``, where 1.0 is 1.
    """
    if isinstance(overlap, bool) or overlap < 0:
        raise ValueError(f"overlap must be >= 0, got {overlap!r}")
    if isinstance(overlap, float) and not (overlap >= 1 and overlap.is_integer()):
        if not 0 <= overlap < 1:
            raise ValueError("a fractional overlap must satisfy 0 <= overlap < 1")
        overlap = int(budget * overlap)
    if overlap >= budget:
        raise ValueError(f"overlap ({overlap}) must be smaller than budget ({budget})")
    return int(overlap)


def _validate(  # pylint: disable=too-many-arguments,too-many-positional-arguments
    counter: TokenCounter,
    budget: int,
    min_tokens: int,
    merge: str,
    split: str,
    merge_metadata: str,
    oversize: str,
) -> None:
    """Reject every argument the two passes would otherwise misinterpret."""
    if budget < 1:
        raise ValueError("budget must be greater than 0")
    if min_tokens < 0:
        raise ValueError("min_tokens must not be negative")
    if not callable(counter):
        raise ValueError(f"counter must be callable, got {type(counter).__name__}")
    _check_enum("merge", merge, _MERGES)
    _check_enum("split", split, _SPLITS)
    _check_enum("merge_metadata", merge_metadata, _MERGE_METADATAS)
    _check_enum("oversize", oversize, _OVERSIZES)


def _boundary(c: dict, boundary_keys: tuple[str, ...]) -> tuple:
    """The boundary signature of one chunk: its `boundary_keys` values as text."""
    meta = c.get("metadata") or {}
    return tuple(str(meta.get(k)) for k in boundary_keys)


def _merge_forward(  # pylint: disable=too-many-arguments,too-many-positional-arguments
    items: list[dict],
    counter: TokenCounter,
    budget: int,
    *,
    min_tokens: int,
    merge_metadata: str,
    respect_boundaries: bool,
    boundary_keys: tuple[str, ...],
) -> list[dict]:
    """Pass 1 — join each undersized chunk into the one that follows it."""
    merged: list[dict] = []
    pending: dict | None = None
    for c in items:
        if pending is None:
            pending = c
            continue
        same = (not respect_boundaries) or _boundary(pending, boundary_keys) == _boundary(
            c, boundary_keys
        )
        joined = f"{pending['content']}\n\n{c['content']}"
        if counter(pending["content"]) < min_tokens and same and counter(joined) <= budget:
            pending = {
                **pending,
                "content": joined,
                "metadata": _merge_meta(
                    pending.get("metadata") or {}, c.get("metadata") or {}, merge_metadata
                ),
            }
        else:
            merged.append(pending)
            pending = c
    if pending is not None:
        merged.append(pending)
    return merged


def _refit_one(  # pylint: disable=too-many-arguments,too-many-positional-arguments
    c: dict,
    counter: TokenCounter,
    budget: int,
    split: str,
    oversize: str,
    overlap_tokens: int = 0,
) -> list[dict]:
    """Pass 2 — `c` unchanged when it already fits, otherwise its split parts."""
    text = c.get("content") or ""
    if counter(text) <= budget or oversize == "keep":
        return [c]
    if oversize == "error":
        raise ValueError(
            f"chunk of {counter(text)} tokens exceeds budget {budget} and "
            f"oversize='error' (content_type={c.get('content_type')!r})"
        )

    final = _split_parts(text, counter, budget, split, overlap_tokens)

    out: list[dict] = []
    for i, piece in enumerate(final):
        meta = dict(c.get("metadata") or {})
        meta["fit_part"] = i + 1
        meta["fit_total"] = len(final)
        out.append({**c, "content": piece, "metadata": meta})
    return out
