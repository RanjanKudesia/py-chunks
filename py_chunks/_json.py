"""Structured JSON output: ``get_json``.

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
        data, name = path.read_bytes(), filename or path.name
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
