"""The numeric mode arguments: one set of rules on every entry point."""
# pylint: disable=missing-function-docstring
import pytest

import py_chunks

WINDOW = "window_size must be greater than 0"
OVERLAP = "overlap must be less than window_size"
NEGATIVE = "overlap must be 0 or more"
SENTENCES = "sentences_per_chunk must be greater than 0"
PARAGRAPHS = "paragraphs_per_page must be greater than 0"

TEXT = b"One sentence. Another one.\n\nA second paragraph.\n"
TABLE = b"a,b\n1,2\n3,4\n"
SOURCES = {"a.txt": TEXT, "a.md": TEXT, "a.html": b"<p>One. Two.</p>", "a.csv": TABLE}

BAD = [
    ("sliding_window", {"window_size": 0}, WINDOW),
    ("sliding_window", {"window_size": -1}, WINDOW),
    ("sliding_window", {"overlap": -1}, NEGATIVE),
    ("sliding_window", {"window_size": 2, "overlap": 2}, OVERLAP),
    ("sliding_window", {"window_size": 2.5}, "window_size must be an integer, got 2.5"),
    ("sentence", {"sentences_per_chunk": 0}, SENTENCES),
    ("sentence", {"sentences_per_chunk": -3}, SENTENCES),
    ("page_aware", {"paragraphs_per_page": 0}, PARAGRAPHS),
    ("page_aware", {"paragraphs_per_page": -1}, PARAGRAPHS),
]
IGNORED = {"window_size": -1, "overlap": -5, "paragraphs_per_page": float("nan")}


def _calls(name, data, tmp_path, mode, kwargs):
    path = tmp_path / name
    path.write_bytes(data)
    yield lambda: py_chunks.get_chunks(data, filename=name, mode=mode, **kwargs)
    yield lambda: py_chunks.get_chunks(str(path), mode=mode, **kwargs)
    yield lambda: list(py_chunks.stream_chunks(str(path), mode=mode, **kwargs))
    yield lambda: list(py_chunks.stream_chunks(data, filename=name, mode=mode, **kwargs))
    yield lambda: py_chunks.chunk_document(
        py_chunks.get_json(data, filename=name), mode=mode, **kwargs)


@pytest.mark.parametrize("name", ["a.txt", "a.md", "a.html"])
@pytest.mark.parametrize("mode,kwargs,message", BAD)
def test_bad_argument_of_the_mode(tmp_path, name, mode, kwargs, message):
    for call in _calls(name, SOURCES[name], tmp_path, mode, kwargs):
        with pytest.raises(ValueError) as error:
            call()
        assert str(error.value) == message


@pytest.mark.parametrize("name", ["a.txt", "a.html", "a.csv"])
def test_unread_arguments_are_ignored(tmp_path, name):
    for call in _calls(name, SOURCES[name], tmp_path, "default", IGNORED):
        assert call()


@pytest.mark.parametrize("value", [0, -1])
@pytest.mark.parametrize("mode", ["default", "row", "sliding_window", "page_aware"])
def test_tables_read_sentences_per_chunk_in_every_mode(tmp_path, mode, value):
    if mode == "row":
        path = tmp_path / "a.csv"
        path.write_bytes(TABLE)
        calls = [lambda: py_chunks.chunk_document(
            py_chunks.get_json(str(path)), mode="default", sentences_per_chunk=value)]
    else:
        calls = _calls("a.csv", TABLE, tmp_path, mode, {"sentences_per_chunk": value})
    for call in calls:
        with pytest.raises(ValueError) as error:
            call()
        assert str(error.value) == SENTENCES


def test_format_chunkers_share_the_rules(tmp_path):
    path = tmp_path / "a.csv"
    path.write_bytes(TABLE)
    assert py_chunks.chunk_csv(str(path), window_size=0, overlap=-1)[0]
    with pytest.raises(ValueError, match="rows_per_chunk must be greater than 0"):
        py_chunks.chunk_csv(str(path), rows_per_chunk=-1)
    with pytest.raises(ValueError, match=NEGATIVE):
        py_chunks.chunk_csv(str(path), mode="sliding_window", overlap=-1)
