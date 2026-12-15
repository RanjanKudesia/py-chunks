"""Structured JSON output: ``get_json``, and back: ``chunk_document`` /
``render_markdown``.

The document comes from the engine's native parse of the format (never from
its markdown) and is identical, byte for byte, to what rs-chunks and
js-chunks emit. Schema: ``chunk-engine/document@1``.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from . import _rust


def get_json(source, *, filename: str | None = None) -> dict[str, Any]:
    """Return the structured document for ``source`` as a dict.

    Accepts a file path, bytes-like data, or a file-like object — the same
    sources as ``get_markdown``. ``filename`` supplies the extension when the
    source does not carry one.

    Raises:
        ValueError: the format has no structured output yet.
        RuntimeError: the file could not be parsed.
        FileNotFoundError: a path that is not a file.
    """
    if isinstance(source, (str, Path)):
        path = Path(source)
        if not path.is_file():
            raise FileNotFoundError(f"File not found: {source}")
        # The path as given, as `get_chunks(path)` passes it: `.doc` / `.ppt`
        # chunks report it as `source`, and the document must say the same.
        data, name = path.read_bytes(), filename or str(source)
    elif isinstance(source, (bytes, bytearray, memoryview)):
        if not filename:
            raise ValueError("filename is required when source is bytes")
        data, name = bytes(source), filename
    elif hasattr(source, "read"):
        name = filename or getattr(source, "name", None)
        if not name:
            raise ValueError("filename is required for file-like objects without a .name")
        raw = source.read()
        data = raw if isinstance(raw, bytes) else raw.encode()
    else:
        raise TypeError(f"Unsupported source type: {type(source).__name__}")
    return json.loads(_rust.get_json_from_bytes(data, str(name)))


def _as_json(doc: dict[str, Any] | str) -> str:
    if isinstance(doc, str):
        return doc
    if isinstance(doc, dict):
        return json.dumps(doc, ensure_ascii=False, separators=(",", ":"))
    raise TypeError(f"doc must be a dict or a JSON string, not {type(doc).__name__}")


def chunk_document(
    doc: dict[str, Any] | str,
    *,
    mode: str = "default",
    window_size: int = 3,
    overlap: int = 1,
    sentences_per_chunk: int = 3,
    paragraphs_per_page: int = 15,
) -> list[dict[str, Any]]:
    """Chunk a structured document — ``get_json``'s output, edited or not.

    Takes the modes and parameters of ``get_chunks``. For an unedited document
    the chunks are identical to ``get_chunks`` on the file it came from; after
    an edit they follow the edit (a removed block's text is gone, reordered
    blocks are chunked in their new order). Word documents only, for now.

    Raises:
        TypeError: ``doc`` is neither a dict nor a string.
        ValueError: unknown mode or bad parameters; a format with no chunker
            from JSON yet.
        RuntimeError: not a ``chunk-engine/document@1`` document (malformed
            JSON, another schema, an unknown block type).
    """
    result = _rust.chunk_document(
        _as_json(doc), mode, window_size, overlap, sentences_per_chunk, paragraphs_per_page,
    )
    return result["chunks"]


def render_markdown(doc: dict[str, Any] | str) -> str:
    """Markdown for a structured document; for an unedited one, identical to
    ``get_markdown`` on the file it came from. Errors as ``chunk_document``."""
    return _rust.render_markdown(_as_json(doc))
