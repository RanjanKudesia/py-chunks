"""Spreadsheet numbers as the sheet shows them, merged cells and comments
arrive through the binding. The engine's own tests cover the formats."""
import io

import pytest

import py_chunks

openpyxl = pytest.importorskip("openpyxl")


def _workbook() -> bytes:
    from openpyxl.comments import Comment

    book = openpyxl.Workbook()
    sheet = book.active
    sheet.title = "Sales"
    sheet.append(["Region", "Share", "Price", "Zip"])
    sheet.append(["North", 0.25, 1148, 501])
    sheet.append([None, 0.75, 2, 502])
    for cell, code in (("B2", "0%"), ("C2", "$#,##0.00"), ("D2", "00000")):
        sheet[cell].number_format = code
    sheet.merge_cells("A2:A3")
    sheet["B2"].comment = Comment("check this", "Ann")
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


def test_formatted_numbers_merged_cells_and_comments():
    data = _workbook()
    doc = py_chunks.get_json(data, filename="s.xlsx")

    table = next(b for b in doc["blocks"] if b["type"] == "table")
    row = table["rows"][1]["cells"]
    assert [(c["text"], c.get("value")) for c in row[1:]] == [
        ("25%", "0.25"), ("$1,148.00", "1148"), ("00501", "501")]
    assert [c["type"] for c in row[1:]] == ["number"] * 3
    assert table["rows"][2]["cells"][0]["text"] == ""  # the grid stays as in the file

    assert doc["annotations"]["sheets"][0]["merged_cells"] == ["A2:A3"]
    [note] = doc["annotations"]["comments"]
    assert (note["author"], note["text"], note["sheet"], note["cell"]) == (
        "Ann", "check this", "Sales", "B2")
    assert table["comments"] == [note["id"]]

    chunks = py_chunks.get_chunks_from_bytes(data, "s.xlsx")
    text = "\n".join(c["content"] for c in chunks)
    assert "25%" in text and "$1,148.00" in text and "00501" in text
    assert text.count("North") == 2  # the merge repeats down its rows
    assert "check this" not in text
    assert "> **Comment by Ann (B2):** check this" in py_chunks.get_markdown(data, filename="s.xlsx")
    assert py_chunks.chunk_document(doc) == chunks
