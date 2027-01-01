#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
command -v python3 >/dev/null || { echo "Python 3 is required." >&2; exit 1; }
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
printf '\nDesktop installation ready. Run: .venv/bin/python main.py\n'
