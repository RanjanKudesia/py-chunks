"""The one check of the numeric mode arguments, shared by every entry point.

A mode reads only some of them and ignores the rest, whatever their value.
CSV, TSV and spreadsheets also read ``sentences_per_chunk`` (their rows in a
chunk) in every mode. The messages are the engine's own; js-chunks applies the
same rules.
"""
from __future__ import annotations

import functools
import inspect

_TABLE_SUFFIXES = (
    ".csv", ".tsv", ".xlsx", ".xls", ".xlsm", ".xlsb", ".ods", ".xltx", ".xltm",
)
# Argument -> the mode that reads it. In the order the engine checks them.
_READ_BY = {
    "sentences_per_chunk": "sentence",
    "rows_per_chunk": None,  # only the table chunkers have it: always read
    "window_size": "sliding_window",
    "overlap": "sliding_window",
    "paragraphs_per_page": "page_aware",
    "slides_per_chunk": "page_aware",
}
_UNREAD = {"window_size": 1, "overlap": 0, "paragraphs_per_page": 1, "slides_per_chunk": 1}
_HUGE = 2**31 - 1  # larger than any document; also fits the engine's integer


def _is_table(args) -> bool:
    name = args.get("ext") or args.get("filename") or args.get("file_path")
    return str(name).lower().endswith(_TABLE_SUFFIXES)


def _check(args) -> None:
    mode = args.get("mode")
    table = _is_table(args)
    for name, reader in _READ_BY.items():
        value = args.get(name)
        if not isinstance(value, (int, float)):
            continue  # absent, None, or a wrong type the engine rejects
        read = reader is None or mode == reader or (table and name == "sentences_per_chunk")
        if not read:
            # Ignored, but still passed on: hand the engine a harmless value.
            if name != "sentences_per_chunk":
                args[name] = _UNREAD[name]
            elif not isinstance(value, int) or not 0 <= value <= _HUGE:
                args[name] = 0  # which a table refuses, and nothing else reads
            continue
        if not isinstance(value, int):
            raise ValueError(f"{name} must be an integer, got {value}")
        if name == "overlap":
            if value < 0:
                raise ValueError("overlap must be 0 or more")
            window = args.get("window_size")
            if isinstance(window, int) and value >= window:
                raise ValueError("overlap must be less than window_size")
        elif value <= 0:
            # `slides_per_chunk` is the pptx spelling of the same argument.
            shown = "paragraphs_per_page" if name == "slides_per_chunk" else name
            raise ValueError(f"{shown} must be greater than 0")
        args[name] = min(value, _HUGE)


def checked(func):
    """Apply the argument rules to ``func`` before it runs."""
    signature = inspect.signature(func)

    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        bound = signature.bind(*args, **kwargs)
        bound.apply_defaults()
        _check(bound.arguments)
        return func(*bound.args, **bound.kwargs)

    return wrapper
