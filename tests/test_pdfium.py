"""PDFium must be inside the installed package: it draws pages that have no text."""

import sys
from pathlib import Path

import py_chunks

LIBRARY = {"win32": "pdfium.dll", "darwin": "libpdfium.dylib"}.get(
    sys.platform, "libpdfium.so"
)


def _vector_only_pdf() -> bytes:
    """One page with a black square: no text, no embedded image."""
    content = "0 0 0 rg 0 0 72 72 re f"
    objects = [
        "<</Type/Catalog/Pages 2 0 R>>",
        "<</Type/Pages/Kids[3 0 R]/Count 1>>",
        "<</Type/Page/Parent 2 0 R/MediaBox[0 0 144 72]/Contents 4 0 R>>",
        f"<</Length {len(content)}>>stream\n{content}\nendstream",
    ]
    data = "%PDF-1.4\n"
    xref = "xref\n0 5\n0000000000 65535 f \n"
    for number, obj in enumerate(objects, 1):
        xref += f"{len(data):010} 00000 n \n"
        data += f"{number} 0 obj\n{obj}\nendobj\n"
    start = len(data)
    data += f"{xref}trailer\n<</Size 5/Root 1 0 R>>\nstartxref\n{start}\n%%EOF"
    return data.encode("ascii")


def test_library_and_licences_are_in_the_package():
    package = Path(py_chunks.__file__).parent
    assert (package / LIBRARY).is_file(), f"{LIBRARY} is missing from {package}"
    assert (package / "pdfium-licenses" / "pdfium.txt").is_file()


def test_a_page_with_no_text_is_drawn(tmp_path):
    path = tmp_path / "vector.pdf"
    path.write_bytes(_vector_only_pdf())
    result = py_chunks.get_markdown(str(path), list_images=True)
    assert list(result.images) == ["page_1.png"]
    assert result.images["page_1.png"].startswith(b"\x89PNG")
