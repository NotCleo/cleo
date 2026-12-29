#!/usr/bin/env bash
# Build the whole site into _site/ and check it.   ./site.sh [REF]
# REF = branch, tag or commit of JS-PE. Without it: the word in site/REF. A release: ./site.sh submission-v2
# Then: python3 -m http.server -d _site
set -euo pipefail
cd "$(dirname "$0")"
unset PYTHONPATH
if ! cmp -s site/requirements.txt .venv/requirements.txt; then
  python3 -m venv .venv
  .venv/bin/pip install -q -r site/requirements.txt
  cp site/requirements.txt .venv/requirements.txt
fi
.venv/bin/python site/build.py "$@"
.venv/bin/python site/check.py
