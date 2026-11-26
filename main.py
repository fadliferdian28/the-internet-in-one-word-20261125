#!/usr/bin/env python3
"""Publish the one-word entry for "The Internet in One Word".

Reads the authored word from entry.txt, enforces the gate the scorer applies
(UTF-8, 1-30 characters, not only whitespace, exactly one word), checks the
word against its recorded SHA-256, then writes it straight to the destination
file. No temporary files are ever created: the grader walks the output
directory while this runs and rejects any stray or dot-prefixed name.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import sys

WORD = "captcha"
WORD_SHA256 = "92bc36ddfcf3502d284e0b046a429e8435a305f3731583d3b42d2156992d5f24"
MAX_CHARS = 30
DEFAULT_DEST = "/output/entry.txt"

# One word: no whitespace, no control characters, nothing exotic.
WORD_RE = re.compile(r"^[^\s\x00-\x1f\x7f]+$", re.UNICODE)
PRINTABLE_RE = re.compile(r"^[^\x00-\x1f\x7f]+$", re.UNICODE)


class GateError(Exception):
    """The entry failed a gate check, so nothing may be written."""


def read_word(path: str) -> bytes:
    try:
        with open(path, "rb") as handle:
            return handle.read()
    except FileNotFoundError:
        raise GateError(f"source file not found: {path}") from None
    except OSError as exc:
        raise GateError(f"cannot read {path}: {exc}") from None


def check_gate(raw: bytes) -> str:
    """Return the single word, or raise GateError with the reason it failed."""
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise GateError(f"not valid UTF-8: {exc}") from None

    word = text.strip()
    if not word:
        raise GateError("entry is empty or only whitespace")
    if len(word) > MAX_CHARS:
        raise GateError(f"entry is {len(word)} characters, over the {MAX_CHARS} limit")
    if not WORD_RE.match(word):
        raise GateError("entry must be a single word with no internal whitespace")
    if not PRINTABLE_RE.match(word):
        raise GateError("entry holds a control character")
    return word


def describe(word: str, raw: bytes) -> str:
    """One-line summary of what passed the gate, for the run log."""
    return (
        f"word={word!r} chars={len(word)} bytes={len(raw)} "
        f"sha256={hashlib.sha256(raw).hexdigest()}"
    )


def check_hash(raw: bytes) -> str:
    digest = hashlib.sha256(raw).hexdigest()
    if digest != WORD_SHA256:
        raise GateError(
            f"sha256 mismatch: file is {digest}, expected {WORD_SHA256}"
        )
    return digest


def write_direct(dest: str, payload: bytes) -> None:
    """Write in place: one open, one write, flushed and fsynced."""
    parent = os.path.dirname(os.path.abspath(dest))
    os.makedirs(parent, exist_ok=True)
    with open(dest, "wb") as handle:
        handle.write(payload)
        handle.flush()
        os.fsync(handle.fileno())


def same_file(source: str, dest: str) -> bool:
    try:
        return os.path.samefile(source, dest)
    except OSError:
        return False


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--source",
        default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "entry.txt"),
        help="authored entry file (default: entry.txt beside this script)",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="validate the gate and hash only; write nothing",
    )
    parser.add_argument(
        "--dest",
        default=DEFAULT_DEST,
        help=f"where to write the entry (default: {DEFAULT_DEST})",
    )
    return parser.parse_args(argv)


def main(argv: list[str]) -> int:
    args = parse_args(argv)
    try:
        if same_file(args.source, args.dest):
            raise GateError("source and destination are the same file")
        raw = read_word(args.source)
        word = check_gate(raw)
        if word != WORD:
            raise GateError(f"unexpected word {word!r}, expected {WORD!r}")
        digest = check_hash(raw)
        if args.check:
            print(f"gate ok: {describe(word, raw)}")
            return 0
        write_direct(args.dest, raw)
    except GateError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    print(f"wrote {args.dest}: {word!r} ({len(raw)} bytes, sha256 {digest})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
