"""get_json: the Python surface over the engine's structured document.

Structural expectations live in rs-chunks/tests/get_json.rs; this checks the
binding — source types, errors, and that Python returns the engine's exact
bytes (parity is the product claim).
"""
import io
import json
from pathlib import Path

import pytest

import py_chunks
from py_chunks import _rust

FIX = Path(__file__).resolve().parents[2] / "test_files"
TABLES = FIX / "docx" / "tables.docx"


def test_every_source_type_gives_the_same_document():
    data = TABLES.read_bytes()
    by_path = py_chunks.get_json(TABLES)
    assert by_path == py_chunks.get_json(str(TABLES))
    assert by_path == py_chunks.get_json(data, filename="tables.docx")
    assert by_path == py_chunks.get_json(io.BytesIO(data), filename="t.docx")
    assert by_path["schema"] == "chunk-engine/document@1"
    assert by_path["format"] == "docx"


def test_rowspans_survive_the_binding():
    doc = py_chunks.get_json(TABLES)
    spans = [(c["text"], c["rowspan"]) for b in doc["blocks"] if b["type"] == "table"
             for r in b["rows"] for c in r["cells"] if "rowspan" in c]
    assert spans == [("Engineering", 3), ("Marketing", 2)]


def test_python_returns_the_engine_bytes_unchanged():
    raw = _rust.get_json_from_bytes(TABLES.read_bytes(), "tables.docx")
    assert json.dumps(py_chunks.get_json(TABLES), ensure_ascii=False,
                      separators=(",", ":")) == raw


def test_unsupported_format_raises_value_error():
    with pytest.raises(ValueError, match="get_json does not support '.csv'"):
        py_chunks.get_json(b"a,b\n1,2\n", filename="t.csv")


def test_bad_inputs():
    with pytest.raises(FileNotFoundError):
        py_chunks.get_json("/nonexistent/x.docx")
    with pytest.raises(ValueError, match="filename is required"):
        py_chunks.get_json(b"PK")
    # Same contract as get_markdown: unparseable input is a RuntimeError.
    with pytest.raises(RuntimeError, match="not a valid zip"):
        py_chunks.get_json(b"not a zip", filename="x.docx")
