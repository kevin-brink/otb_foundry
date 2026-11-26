#!/usr/bin/env bash
set -euo pipefail
BASE="${XDG_DATA_HOME:-$HOME/.local/share}/otb-foundry"
[[ -f "$BASE/previous-release.txt" ]] || { echo 'No prior trial release recorded.'; exit 1; }
PREV=$(cat "$BASE/previous-release.txt")
case "$PREV" in "$BASE/releases/"*) ;; *) echo 'Invalid release path'; exit 1;; esac
[[ -f "$PREV/foundry.py" && -x "$PREV/venv/bin/python" ]] || { echo 'Previous release unavailable'; exit 1; }
ln -sfn "$PREV" "$BASE/current"
echo 'Previous release selected. Config and saves were not changed. Restart Foundry.'
