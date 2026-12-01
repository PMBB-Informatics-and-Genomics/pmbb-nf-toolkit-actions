#!/usr/bin/env python3
"""Render nextflow_schema.json parameter tables into README.md between markers.

Usage: schema_to_md.py [--schema nextflow_schema.json] [--readme README.md] [--check]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

START, END = "<!-- params:start -->", "<!-- params:end -->"


def _groups(schema: dict):
    defs = schema.get("$defs") or schema.get("definitions") or {}
    referenced = [r["$ref"].split("/")[-1] for r in schema.get("allOf", []) if "$ref" in r]
    for key in referenced:
        if key not in defs:
            raise SystemExit(f"nextflow_schema.json allOf references missing group '{key}'")
    order = referenced + [k for k in defs if k not in referenced]
    for key in order:
        g = defs[key]
        yield g.get("title", key), g.get("description", ""), g.get("properties", {}), g.get("required", [])
    if schema.get("properties"):
        yield "Other parameters", "", schema["properties"], schema.get("required", [])


def _esc(s) -> str:
    return str(s).replace("|", "\\|").replace("\n", " ")


def _default(v) -> str:
    if v is None:
        return ""
    if isinstance(v, bool):
        text = str(v).lower()
    elif isinstance(v, (list, dict)):
        text = json.dumps(v)
    elif v == "":
        text = '""'
    else:
        text = str(v)
    # GFM tables need pipes escaped even inside code spans.
    escaped = text.replace("|", "\\|")
    return f"`{escaped}`"


def render(schema: dict) -> str:
    lines: list[str] = []
    for title, desc, props, req in _groups(schema):
        visible = {k: v for k, v in props.items() if not v.get("hidden")}
        if not visible:
            continue
        lines += [f"### {title}", ""]
        if desc:
            lines += [_esc(desc), ""]
        lines += ["| Parameter | Type | Default | Required | Description |", "|---|---|---|---|---|"]
        for name, p in visible.items():
            lines.append(f"| `--{name}` | {p.get('type', '')} | {_default(p.get('default'))} | "
                         f"{'yes' if name in req else ''} | {_esc(p.get('description', ''))} |")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def splice(readme: str, block: str) -> str:
    if START not in readme or END not in readme:
        raise SystemExit(f"README is missing the {START} / {END} markers")
    if readme.count(START) != 1:
        raise SystemExit(f"README must contain exactly one {START} marker")
    if readme.count(END) != 1:
        raise SystemExit(f"README must contain exactly one {END} marker")
    if readme.index(START) > readme.index(END):
        raise SystemExit(f"README START marker {START} must come before END marker {END}")
    head, rest = readme.split(START, 1)
    _, tail = rest.split(END, 1)
    return f"{head}{START}\n{block}{END}{tail}"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--schema", default="nextflow_schema.json")
    ap.add_argument("--readme", default="README.md")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args(argv)
    schema = json.loads(Path(args.schema).read_text())
    path = Path(args.readme)
    old = path.read_text()
    new = splice(old, render(schema))
    if args.check:
        if new != old:
            print("README parameter tables are out of date with nextflow_schema.json. "
                  "Run: python3 schema_to_md.py", file=sys.stderr)
            return 1
        return 0
    path.write_text(new)
    return 0


if __name__ == "__main__":
    sys.exit(main())
