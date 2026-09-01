"""0.6.4's token features: the budget floor, coercion, overlap, chunk_text.

The budget test is the release's reason to exist: fit_tokens advertised
"0 chunks over budget" and silently broke it on any whitespace-free run,
because the split ladder bottomed out at str.split() (gap review G-A).
"""
import pytest

import py_chunks

tiktoken = pytest.importorskip("tiktoken")

ENC = tiktoken.get_encoding("cl100k_base")


def _count(s: str) -> int:
    return len(ENC.encode(s))


def _chunk(text: str) -> list[dict]:
    return [{"content": text, "content_type": "plain_paragraph", "metadata": {"page_number": 1}}]


class TestBudgetFloor:
    """oversize='split' must hold the budget on EVERY input."""

    CASES = {
        "cjk": "事実上の標準として広く利用されている形式である" * 20,
        "url": "https://example.com/" + "segment/" * 120,
        "base64": "QmFzZTY0IGRhdGEgd2l0aCBubyB3aGl0ZXNwYWNlIGF0IGFsbA==" * 30,
    }

    @pytest.mark.parametrize("name", CASES)
    @pytest.mark.parametrize("budget", [32, 64, 128])
    def test_whitespace_free_text_respects_the_budget(self, name, budget):
        out = py_chunks.fit_tokens(_chunk(self.CASES[name]), _count, budget)
        over = [_count(c["content"]) for c in out if _count(c["content"]) > budget]
        assert not over, f"{name}@{budget}: parts over budget: {over}"
        # And losslessly: the parts reassemble to the input.
        assert "".join(c["content"] for c in out) == self.CASES[name]

    def test_english_prose_control_unchanged(self):
        text = "A perfectly ordinary sentence. " * 40
        out = py_chunks.fit_tokens(_chunk(text), _count, 64)
        assert all(_count(c["content"]) <= 64 for c in out)
        assert all(" " in c["content"] for c in out), "prose should split on structure, not chars"


class TestCounterCoercion:
    def test_tiktoken_encoding_object(self):
        out = py_chunks.fit_tokens(_chunk("word " * 300), ENC, 64)
        assert all(_count(c["content"]) <= 64 for c in out)

    @pytest.mark.parametrize("name", ["cl100k_base", "gpt-4"])
    def test_name_strings(self, name):
        out = py_chunks.fit_tokens(_chunk("word " * 300), name, 64)
        assert all(_count(c["content"]) <= 64 for c in out)

    def test_plain_callable_still_works(self):
        out = py_chunks.fit_tokens(_chunk("word " * 300), _count, 64)
        assert all(_count(c["content"]) <= 64 for c in out)

    def test_garbage_is_rejected_with_a_naming_error(self):
        with pytest.raises(ValueError, match="could not resolve"):
            py_chunks.fit_tokens(_chunk("x"), "no-such-tokenizer-xyz", 64)

    def test_kwargs_with_plain_callable_rejected(self):
        with pytest.raises(ValueError, match="tokenizer_kwargs"):
            py_chunks.fit_tokens(_chunk("x"), _count, 64, tokenizer_kwargs={"a": 1})


class TestOverlap:
    """Overlap must never push a part over budget."""

    LONG = "事実上の標準として広く利用されている" * 40

    @pytest.mark.parametrize("overlap", [8, 16, 0.25])
    def test_overlapped_parts_respect_the_budget(self, overlap):
        out = py_chunks.fit_tokens(_chunk(self.LONG), ENC, 96, overlap=overlap)
        assert len(out) > 1
        assert all(_count(c["content"]) <= 96 for c in out), "overlap broke the budget"

    def test_consecutive_parts_share_text(self):
        # Each part begins with a SUFFIX of its predecessor — that suffix is
        # the overlap. (Asserting b.startswith(a[-4:]) was wrong: with a
        # 66-char overlap, a's last 4 chars sit at position 62 of b.)
        out = py_chunks.fit_tokens(_chunk(self.LONG), ENC, 96, overlap=16)
        for a, b in zip(out, out[1:]):
            a_text, b_text = a["content"], b["content"]
            shared = max(
                (i for i in range(1, min(len(a_text), len(b_text)) + 1)
                 if b_text.startswith(a_text[-i:])),
                default=0,
            )
            assert shared >= 8, f"overlap too small to be real: {shared} chars"

    @pytest.mark.parametrize("bad", [-1, 1.0, 96, 200])
    def test_invalid_overlap_rejected(self, bad):
        with pytest.raises(ValueError):
            py_chunks.fit_tokens(_chunk("x"), ENC, 96, overlap=bad)


class TestChunkText:
    def test_bare_string_chunks_like_txt(self):
        text = "First paragraph of sufficient length to stand alone.\n\n" * 5
        via_text = py_chunks.chunk_text(text)
        via_bytes = py_chunks.get_chunks_from_bytes(text.encode(), "text.txt")
        assert [c["content"] for c in via_text] == [c["content"] for c in via_bytes]
        assert via_text[0]["metadata"]["document_metadata"]["source_type"] == "txt"

    def test_non_string_rejected(self):
        with pytest.raises(TypeError, match="chunk_text takes a str"):
            py_chunks.chunk_text(b"bytes")

    def test_composes_with_fit_tokens(self):
        text = "A sentence of ordinary words. " * 200
        fitted = py_chunks.fit_tokens(py_chunks.chunk_text(text), ENC, 64)
        assert all(_count(c["content"]) <= 64 for c in fitted)
