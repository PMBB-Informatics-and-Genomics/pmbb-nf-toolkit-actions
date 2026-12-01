#!/usr/bin/env python3
"""Fail when files contain PMBB/LPC site-specific strings.

Usage:
  scrub_check.py              scan every git-tracked file
  scrub_check.py FILE [...]   scan the given files (pre-commit mode)

Lines containing 'scrub:allow' are skipped. Glob patterns in ./.scrubignore are skipped.
"""
from __future__ import annotations

import fnmatch
import re
import subprocess
import sys
from pathlib import Path
from typing import NamedTuple

RULES: dict[str, re.Pattern[str]] = {
    "lpc-path": re.compile(r"(?<![\w.])/(project|static|appl)(?:/|(?=$|[\s'\",;:)\]]))"),
    "home-path": re.compile(r"/home/(?!runner/|user/|you/)[a-z][\w.-]*/"),
    "lsf-queue": re.compile(r"\bepistasis_(normal|long)\b"),
    "lpc-host": re.compile(r"\bpmacs\.upenn\.edu\b|\bmonza\b", re.IGNORECASE),
    "pmbb-release": re.compile(r"PMBB-Release-20\d\d"),
    "pmbb-id": re.compile(r"\bPMBBID\b|\bPMBB\d{6,}\b"),
    "notion-token": re.compile(r"\b(secret_|ntn_)[A-Za-z0-9]{20,}"),
}
ALLOW_MARK = "scrub:allow"


class Finding(NamedTuple):
    path: str
    line_no: int
    rule: str
    text: str


def scan_text(text: str, path: str) -> list[Finding]:
    found = []
    for n, line in enumerate(text.splitlines(), 1):
        if ALLOW_MARK in line:
            continue
        for rule, rx in RULES.items():
            if rx.search(line):
                found.append(Finding(path, n, rule, line.strip()))
    return found


def scan_file(path: Path) -> list[Finding]:
    data = path.read_bytes()
    if b"\0" in data[:8192]:
        return []
    return scan_text(data.decode("utf-8", errors="replace"), path.as_posix())


def load_ignore(root: Path) -> list[str]:
    f = root / ".scrubignore"
    if not f.exists():
        return []
    return [l.strip() for l in f.read_text().splitlines() if l.strip() and not l.startswith("#")]


def tracked_files() -> list[Path]:
    out = subprocess.run(["git", "ls-files", "-z"], check=True, capture_output=True).stdout
    return [Path(p) for p in out.decode().split("\0") if p]


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    files = [Path(a) for a in argv] or tracked_files()
    globs = load_ignore(Path.cwd())
    findings: list[Finding] = []
    for f in files:
        if not f.is_file() or any(fnmatch.fnmatch(f.as_posix(), g) for g in globs):
            continue
        findings += scan_file(f)
    for x in findings:
        print(f"{x.path}:{x.line_no}: [{x.rule}] {x.text}")
    if findings:
        print(f"\n{len(findings)} site-specific string(s) found. Remove them or move them to "
              "pmbb-nf-toolkit-site. Mark a deliberate exception with 'scrub:allow'.", file=sys.stderr)
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
