#!/usr/bin/env python3
"""Create (first major) or version (later majors) a Zenodo software record for a release tag.

Usage: zenodo_release.py --tag v1.0.0 --repo OWNER/NAME [--sandbox]
Env: ZENODO_TOKEN. Reads .zenodo.json and toolkit.yml in the current directory.
Prints DOI=... and CONCEPT_ID=... ; a new CONCEPT_ID must be added to toolkit.yml by PR.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

API = {False: "https://zenodo.org/api", True: "https://sandbox.zenodo.org/api"}


def is_major(tag: str) -> bool:
    m = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)", tag)
    return bool(m) and int(m[1]) >= 1 and m[2] == "0" and m[3] == "0"


def build_metadata(zenodo_json: dict, version: str) -> dict:
    md = dict(zenodo_json)
    md["version"] = version
    md.setdefault("upload_type", "software")
    return {"metadata": md}


def concept_id(toolkit_yml: str) -> str | None:
    m = re.search(r"^zenodo_concept_id:\s*['\"]?(\d+)['\"]?\s*(?:#.*)?$", toolkit_yml, re.MULTILINE)
    return m[1] if m else None


def _call(method: str, url: str, token: str, body: dict | None = None, data: bytes | None = None) -> dict:
    headers = {"Authorization": f"Bearer {token}"}
    if body is not None:
        data, headers["Content-Type"] = json.dumps(body).encode(), "application/json"
    elif data is not None:
        headers["Content-Type"] = "application/octet-stream"
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    with urllib.request.urlopen(req, timeout=120) as r:
        raw = r.read()
    return json.loads(raw) if raw else {}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", required=True)
    ap.add_argument("--repo", required=True)
    ap.add_argument("--sandbox", action="store_true")
    args = ap.parse_args(argv)
    if not is_major(args.tag):
        print(f"{args.tag} is not a major release; nothing to do.")
        return 0
    token = os.environ.get("ZENODO_TOKEN", "")
    if not token:
        print("error: ZENODO_TOKEN is missing or empty", file=sys.stderr)
        return 1
    try:
        return _release(args, token)
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        print(f"error: Zenodo HTTP {e.code} {e.reason}: {body}", file=sys.stderr)
        return 1


def _release(args: argparse.Namespace, token: str) -> int:
    api = API[args.sandbox]
    version = args.tag.lstrip("v")
    name = args.repo.split("/")[-1]
    tarball = Path(f"/tmp/{name}-{version}.tar.gz")
    subprocess.run(["git", "archive", "--format=tar.gz", f"--prefix={name}-{version}/", "-o", str(tarball), args.tag], check=True)

    cid = concept_id(Path("toolkit.yml").read_text())
    if cid is None:
        draft = _call("POST", f"{api}/deposit/depositions", token, body={})
    else:
        latest = _call("GET", f"{api}/records/{cid}/versions/latest", token)
        nv = _call("POST", f"{api}/deposit/depositions/{latest['id']}/actions/newversion", token)
        draft = _call("GET", nv["links"]["latest_draft"], token)
        for f in draft.get("files", []):
            _call("DELETE", f["links"]["self"], token)
    _call("PUT", f"{draft['links']['bucket']}/{tarball.name}", token, data=tarball.read_bytes())
    _call("PUT", f"{api}/deposit/depositions/{draft['id']}", token,
          body=build_metadata(json.loads(Path(".zenodo.json").read_text()), version))
    pub = _call("POST", f"{api}/deposit/depositions/{draft['id']}/actions/publish", token)
    print(f"DOI={pub['doi']}")
    print(f"CONCEPT_ID={pub['conceptrecid']}")
    if cid is None:
        print(f"::notice::First DOI. Add 'zenodo_concept_id: {pub['conceptrecid']}' and "
              f"'doi: {pub.get('conceptdoi', '')}' to toolkit.yml in a PR.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
