#!/bin/sh
# Image smoke test (CONVENTIONS.md, Image rule). Runs at build time and again in CI without the
# entrypoint, as a non-root user, the way Singularity runs tasks. List every tool the
# pipeline calls (with --version or --help) and import every Python package bin/ uses.
set -eu
ps --version >/dev/null   # Nextflow task metrics
python --version
python -c "import sys"    # replace with: import pandas, numpy, ...
echo "smoke ok"
