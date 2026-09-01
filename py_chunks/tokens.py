"""Token-counter coercion — accept the tokenizers people actually hold.

``fit_tokens`` wants a ``str -> int`` callable. Users hold a tiktoken
``Encoding``, a HuggingFace tokenizer, or just a model name. Rejecting those
with ``counter must be callable`` made every caller write the same three-line
lambda; this module writes it once, lazily, with errors that name what was
tried.

Deliberately dependency-free: ``tiktoken`` and ``transformers`` are imported
only inside the paths that need them, and only when the caller's input asks
for them.
"""

from __future__ import annotations

from typing import Any, Callable

__all__ = ["coerce_counter"]

TokenCounter = Callable[[str], int]


def _wrap_encode(encode: Callable[..., Any], kwargs: dict) -> TokenCounter:
    return lambda s: len(encode(s, **kwargs))


def _from_string(name: str, tokenizer_kwargs: dict) -> TokenCounter:
    """A model or encoding name: tiktoken first, then transformers."""
    tried: list[str] = []
    try:
        import tiktoken  # pylint: disable=import-outside-toplevel

        try:
            return _wrap_encode(tiktoken.get_encoding(name).encode, tokenizer_kwargs)
        except (ValueError, KeyError):
            tried.append(f"tiktoken.get_encoding({name!r})")
        try:
            return _wrap_encode(tiktoken.encoding_for_model(name).encode, tokenizer_kwargs)
        except (ValueError, KeyError):
            tried.append(f"tiktoken.encoding_for_model({name!r})")
    except ImportError:
        tried.append("tiktoken (not installed)")
    try:
        # pylint: disable-next=import-outside-toplevel
        from transformers import AutoTokenizer  # type: ignore[import-untyped]

        tok = AutoTokenizer.from_pretrained(name)
        kwargs = {"add_special_tokens": False, **tokenizer_kwargs}
        return _wrap_encode(tok.encode, kwargs)
    except ImportError:
        tried.append("transformers (not installed)")
    except Exception as exc:  # pylint: disable=broad-exception-caught
        tried.append(f"transformers.AutoTokenizer.from_pretrained({name!r}): {exc}")
    raise ValueError(
        f"could not resolve {name!r} to a tokenizer; tried: " + "; ".join(tried)
    )


def coerce_counter(counter: Any, tokenizer_kwargs: dict | None = None) -> TokenCounter:
    """Turn whatever the caller holds into a ``str -> int``.

    Accepted, in order of checking:

    - a ``str -> int`` callable (used as-is; ``tokenizer_kwargs`` must be empty)
    - a tokenizer object with ``.encode`` — tiktoken ``Encoding``, HuggingFace
      tokenizer, or anything shaped like them. For HuggingFace,
      ``add_special_tokens=False`` is defaulted (a counter that adds BOS/EOS to
      every probe overcounts every chunk); pass ``tokenizer_kwargs`` to
      override.
    - a ``str`` name: tried as a tiktoken encoding (``"cl100k_base"``), then a
      tiktoken model (``"gpt-4"``), then a HuggingFace id.
    """
    kwargs = dict(tokenizer_kwargs or {})

    if isinstance(counter, str):
        return _from_string(counter, kwargs)

    encode = getattr(counter, "encode", None)
    if callable(encode) and not isinstance(counter, type):
        # HuggingFace encoders accept add_special_tokens; tiktoken's does not.
        # Probe once so the returned counter never raises on real input.
        if "add_special_tokens" not in kwargs:
            try:
                encode("", add_special_tokens=False)
                kwargs["add_special_tokens"] = False
            except TypeError:
                pass
        try:
            result = encode("probe", **kwargs)
        except TypeError as exc:
            raise ValueError(
                f"tokenizer_kwargs {kwargs!r} not accepted by "
                f"{type(counter).__name__}.encode: {exc}"
            ) from exc
        if hasattr(result, "__len__"):
            return _wrap_encode(encode, kwargs)

    if callable(counter):
        if kwargs:
            raise ValueError(
                "tokenizer_kwargs was given but the counter is a plain "
                "callable — pass a tokenizer object or name instead"
            )
        return counter

    raise ValueError(
        "counter must be a str->int callable, a tokenizer with .encode, or a "
        f"model/encoding name string; got {type(counter).__name__}"
    )
