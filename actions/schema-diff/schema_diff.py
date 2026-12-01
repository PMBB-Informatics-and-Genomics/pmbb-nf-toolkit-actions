#!/usr/bin/env python3
"""Classify a nextflow_schema.json change for semver (see VERSIONING.md).

Usage: schema_diff.py BASE_SCHEMA HEAD_SCHEMA [--title PR_TITLE] [--labels-out FILE]
Exit 1 if the change is breaking and the PR title lacks '!' (e.g. 'feat!: ...').
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

BREAKING_TITLE = re.compile(r"^[a-z]+(\([^)]*\))?!:")


def flatten(schema: dict) -> dict[str, dict]:
    params: dict[str, dict] = {}
    defs = schema.get("$defs") or schema.get("definitions") or {}
    for src in [*defs.values(), schema]:
        req = set(src.get("required", []))
        for name, p in src.get("properties", {}).items():
            params[name] = {"type": p.get("type"), "default": p.get("default"), "required": name in req}
    return params


def classify(base: dict, head: dict) -> dict:
    b, h = flatten(base), flatten(head)
    reasons, judgement = [], []
    for n in b.keys() - h.keys():
        reasons.append(f"removed --{n}")
    for n in b.keys() & h.keys():
        if b[n]["type"] != h[n]["type"]:
            reasons.append(f"type of --{n}: {b[n]['type']} -> {h[n]['type']}")
        if h[n]["required"] and not b[n]["required"]:
            reasons.append(f"--{n} became required")
        if b[n]["default"] != h[n]["default"]:
            judgement.append(f"default of --{n}: {b[n]['default']!r} -> {h[n]['default']!r}")
    added = sorted(h.keys() - b.keys())
    reasons += [f"new required --{n}" for n in added if h[n]["required"]]
    level = "breaking" if reasons else ("feature" if added else "none")
    return {"level": level, "reasons": sorted(reasons), "judgement": sorted(judgement), "added": added}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("base")
    ap.add_argument("head")
    ap.add_argument("--title", default="")
    ap.add_argument("--labels-out")
    args = ap.parse_args(argv)
    r = classify(json.loads(Path(args.base).read_text()), json.loads(Path(args.head).read_text()))
    print(json.dumps(r, indent=2))
    labels = {"breaking": ["breaking"], "feature": ["feature"], "none": []}[r["level"]]
    if r["judgement"]:
        labels.append("needs-judgement")
    if args.labels_out:
        Path(args.labels_out).write_text("".join(f"{l}\n" for l in labels))
    if r["level"] == "breaking" and not BREAKING_TITLE.match(args.title):
        print("Breaking parameter change: the PR title must use '!' (e.g. 'feat!: ...').", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
