#!/usr/bin/env bash
# Repository-only checks. No phone, network, credentials or root needed.
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -B -m unittest discover -s services/device/tests
bash firmware/codi/test.sh
if command -v git >/dev/null && git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    git diff --check
    git diff --cached --check
fi
