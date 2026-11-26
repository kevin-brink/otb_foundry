#!/usr/bin/env bash
set -euo pipefail
BASE="${XDG_DATA_HOME:-$HOME/.local/share}/otb-foundry"
APPS="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
CFG="${XDG_CONFIG_HOME:-$HOME/.config}"
echo 'Exit Foundry first (System → Power / Recovery, or Ctrl+Shift+Q).'
rm -f "$APPS/otb-foundry-trial.desktop" "$APPS/otb-foundry-diagnostics-trial.desktop" "$CFG/autostart/otb-foundry-trial.desktop"
if [[ -L "$BASE/current" ]]; then unlink "$BASE/current"; fi
echo 'Shortcuts disabled; source, releases, profiles, games, config and saves retained.'
