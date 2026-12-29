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
needs_corpus = pytest.mark.skipif(not TABLES.is_file(), reason="No ../test_files corpus present")


@needs_corpus
def test_every_source_type_gives_the_same_document():
    data = TABLES.read_bytes()
    by_path = py_chunks.get_json(TABLES)
    assert by_path == py_chunks.get_json(str(TABLES))
    assert by_path == py_chunks.get_json(data, filename="tables.docx")
    assert by_path == py_chunks.get_json(io.BytesIO(data), filename="t.docx")
    assert by_path["schema"] == "chunk-engine/document@1"
    assert by_path["format"] == "docx"


@needs_corpus
def test_rowspans_survive_the_binding():
    doc = py_chunks.get_json(TABLES)
    spans = [(c["text"], c["rowspan"]) for b in doc["blocks"] if b["type"] == "table"
             for r in b["rows"] for c in r["cells"] if "rowspan" in c]
    assert spans == [("Engineering", 3), ("Marketing", 2)]


@needs_corpus
def test_python_returns_the_engine_bytes_unchanged():
    raw = _rust.get_json_from_bytes(TABLES.read_bytes(), "tables.docx")
    assert json.dumps(py_chunks.get_json(TABLES), ensure_ascii=False,
                      separators=(",", ":")) == raw


def test_unsupported_format_raises_value_error():
    with pytest.raises(ValueError, match="get_json does not support '.xyz'"):
        py_chunks.get_json(b"a,b\n1,2\n", filename="t.xyz")


def test_bad_inputs():
    with pytest.raises(FileNotFoundError):
        py_chunks.get_json("/nonexistent/x.docx")
    with pytest.raises(ValueError, match="filename is required"):
        py_chunks.get_json(b"PK")
    # Same contract as get_markdown: unparseable input is a RuntimeError.
    with pytest.raises(RuntimeError, match="not a valid zip"):
        py_chunks.get_json(b"not a zip", filename="x.docx")


# ── chunk_document / render_markdown: the JSON back to chunks ───────────────

MODES = ["default", "structural", "section", "semantic", "sentence", "page_aware", "sliding_window"]
PPTX = (".pptx", ".potx", ".potm", ".ppsx", ".ppsm")
SHEETS = (".xlsx", ".xls", ".xlsm", ".xlsb", ".ods", ".xltx", ".xltm")
DELIM = (".csv", ".tsv")
PIPE = (".eml", ".mbox", ".msg", ".odt", ".odp", ".rtf", ".ipynb", ".json", ".jsonl", ".ndjson")
DIRS = ("docx", "docm", "dotx", "dotm", "docx_synthetic", "pdf", *(e[1:] for e in PPTX),
        "excel", "xlsb", "xlsm", "xltx_xltm", "ods", "csv", "tsv", "html", "epub", "md", "txt",
        "eml", "mbox", "msg", "odt", "odp", "rtf", "ipynb", "json", "jsonl", "doc", "ppt")
WORD = sorted(p for d in DIRS for p in (FIX / d).glob("*")
              if p.suffix in {".docx", ".docm", ".dotx", ".dotm", ".pdf", *PPTX, *SHEETS, *DELIM, ".html", ".htm", ".epub", ".md", ".txt", *PIPE, ".doc", ".ppt"})
SHEET_MODES = ["default", "row", "table", "sheet", "semantic", "page_aware", "sliding_window"]
DELIM_MODES = ["default", "row", "sliding_window", "page_aware"]


def _modes(p):
    return SHEET_MODES if p.suffix in SHEETS else DELIM_MODES if p.suffix in DELIM else MODES


def _outcome(f, *a, **k):
    """A result, or the error it raised: both paths must fail the same way."""
    try:
        return f(*a, **k)
    except Exception as e:  # pylint: disable=broad-except
        return (type(e).__name__, str(e))
# PDF `default` ranks headings per page on the file path, document-wide
# from the JSON; these are the files where the two rankings disagree.
RANKED_PER_PAGE_PDFS = {"arxiv_1301.3781_word2vec.pdf", "arxiv_1406.2661_gan.pdf", "arxiv_1409.1556_vgg.pdf", "arxiv_1412.6980_adam.pdf", "arxiv_1502.03167_batchnorm.pdf", "arxiv_1506.02640_yolo.pdf", "arxiv_1512.00567_inception.pdf", "arxiv_1512.03385_resnet.pdf", "arxiv_1608.06993_densenet.pdf", "arxiv_1706.03762_attention.pdf", "arxiv_1810.04805_bert.pdf", "arxiv_2005.14165_gpt3.pdf", "crs_if12215.pdf", "crs_r43434_legislative_research.pdf", "federalregister_2020-17221.pdf", "irs_f1040nr.pdf", "irs_i1040nr.pdf", "nasa_sti_open_api_documentation.pdf", "pdfjs_TAMReview.pdf", "pdfjs_comments.pdf", "pdfjs_freeculture.pdf", "pdfjs_highlights.pdf", "sample-pdf.pdf"}
# Same list as rs-chunks/tests/json_invariant.rs.
KNOWN = {("txt/edge_whitespace_only.txt", "markdown")} | {
    (f"pdf/{n}", "default") for n in RANKED_PER_PAGE_PDFS
}


# Larger files are left to the Rust test of the same invariant: a chunk list per
# mode for each path takes several GB from a file of 10 MB. No file up to this
# size took more than about 2 GB.
MAX_BYTES = 8_000_000


def _readable():
    for p in WORD:
        if p.stat().st_size > MAX_BYTES:
            continue
        try:
            yield p, py_chunks.get_json(p)
        except (RuntimeError, ValueError):
            continue


def _compare(p, doc):
    """(check, equal) per surface, holding one pair of results at a time."""
    yield "markdown", py_chunks.get_markdown(p) == py_chunks.render_markdown(doc)
    for m in _modes(p):
        yield m, _outcome(py_chunks.get_chunks, p, mode=m) == _outcome(py_chunks.chunk_document, doc, mode=m)


@needs_corpus
def test_chunks_and_markdown_from_json_equal_the_file():
    assert len(WORD) >= 100
    assert sum(p.suffix in PPTX for p in WORD) == 64
    assert sum(p.suffix in SHEETS + DELIM for p in WORD) == 148
    assert sum(p.suffix in (".html", ".htm", ".epub") for p in WORD) == 68
    assert sum(p.suffix in (".md", ".txt") for p in WORD) == 83  # incl. docx_synthetic/README.md
    assert sum(p.suffix in PIPE for p in WORD) == 158
    assert sum(p.suffix in (".doc", ".ppt") for p in WORD) == 56
    checked, failures = 0, []
    for p, doc in _readable():
        name = f"{p.parent.name}/{p.name}"
        for check, equal in _compare(p, doc):
            checked += 1
            if equal == ((name, check) in KNOWN):
                failures.append(f"{name} {check}: equal={equal}, listed={(name, check) in KNOWN}")
        del doc  # before the next one is read
    assert checked >= 860 + 64 * 8
    assert not failures, failures


@needs_corpus
def test_a_json_string_and_a_dict_chunk_the_same():
    raw = _rust.get_json_from_bytes(TABLES.read_bytes(), "tables.docx")
    doc = json.loads(raw)
    assert py_chunks.chunk_document(raw, mode="section") == py_chunks.chunk_document(doc, mode="section")
    assert py_chunks.render_markdown(raw) == py_chunks.render_markdown(doc)


@needs_corpus
def test_an_edit_is_chunked_as_edited():
    doc = py_chunks.get_json(TABLES)
    i = next(i for i, b in enumerate(doc["blocks"]) if b["type"] == "paragraph" and len(b["text"]) > 40)
    gone = doc["blocks"].pop(i)["text"]
    assert all(gone not in c["content"] for c in py_chunks.chunk_document(doc))
    assert gone not in py_chunks.render_markdown(doc)


@needs_corpus
def test_bad_documents_raise():
    with pytest.raises(TypeError):
        py_chunks.chunk_document(42)
    with pytest.raises(RuntimeError, match="unsupported schema"):
        py_chunks.chunk_document({"schema": "chunk-engine/document@2", "format": "docx",
                                  "metadata": {}, "blocks": []})
    with pytest.raises(RuntimeError, match="unknown variant"):
        py_chunks.render_markdown('{"schema":"chunk-engine/document@1","format":"docx",'
                                  '"metadata":{},"blocks":[{"type":"poem","id":0}]}')
    with pytest.raises(ValueError, match="not supported yet"):
        py_chunks.chunk_document({"schema": "chunk-engine/document@1", "format": "xyz",
                                  "metadata": {}, "blocks": []})
    with pytest.raises(ValueError):
        py_chunks.chunk_document(py_chunks.get_json(TABLES), mode="nope")
