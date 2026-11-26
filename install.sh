#!/usr/bin/env bash
set -euo pipefail
SRC="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
BASE="${XDG_DATA_HOME:-$HOME/.local/share}/otb-foundry"
CFG="${XDG_CONFIG_HOME:-$HOME/.config}/otb-foundry"
APPS="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
VERSION=1.0.0-trial.1
DEST="$BASE/releases/$VERSION"
if [[ $(uname -s) != Linux ]]; then echo 'Use the browser preview on this computer; native installation requires Linux/Bazzite.'; exit 1; fi
command -v python3 >/dev/null || { echo 'Python 3 required'; exit 1; }
mkdir -p "$BASE/releases" "$CFG" "$APPS"
if [[ -e "$DEST" ]]; then echo "Release already exists: $DEST. Use rollback/uninstall or choose a new release version; no files overwritten."; exit 1; fi
mkdir "$DEST"
for f in foundry.py core.py pads.py ui.html diagnostics.py config.example.json README.md ACCEPTANCE.md CHANGELOG.md simulate.py latency_results.txt uninstall.sh rollback.sh test_core.py test_diagnostics.py; do cp "$SRC/$f" "$DEST/"; done
cp -r "$SRC/art" "$DEST/"
if ! python3 -m venv "$DEST/venv" || ! "$DEST/venv/bin/python" -m pip install 'PySide6>=6.8,<7'; then echo "Dependency installation failed. Existing release untouched. Partial files at $DEST."; exit 1; fi
"$DEST/venv/bin/python" -c 'from PySide6.QtWebEngineWidgets import QWebEngineView'
if [[ ! -f "$CFG/config.json" ]]; then cp "$DEST/config.example.json" "$CFG/config.json"; chmod 600 "$CFG/config.json"; fi
# If an earlier alpha config exists, preserve it; merge missing trial defaults only.
"$DEST/venv/bin/python" - "$CFG/config.json" "$DEST/config.example.json" <<'PY'
import json,sys,pathlib,shutil,os,tempfile
p=pathlib.Path(sys.argv[1]); old=json.loads(p.read_text()); defaults=json.loads(pathlib.Path(sys.argv[2]).read_text())
assert isinstance(old,dict)
if any(k not in old for k in defaults):
    shutil.copy2(p,p.with_name('config.pre-trial.json'))
    with tempfile.NamedTemporaryFile('w',dir=p.parent,delete=False) as f:
        json.dump({**defaults,**old},f,indent=2); name=f.name
    os.replace(name,p)
PY
if [[ -L "$BASE/current" ]]; then readlink "$BASE/current" > "$BASE/previous-release.txt"; fi
ln -sfn "$DEST" "$BASE/current"
cat > "$BASE/launch-trial.sh" <<'EOF'
#!/usr/bin/env bash
set -e
BASE="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
DIR="$(readlink -f "$BASE/current")"
exec "$DIR/venv/bin/python" "$DIR/foundry.py" "$@"
EOF
chmod +x "$BASE/launch-trial.sh"
cat > "$APPS/otb-foundry-trial.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=OTB FOUNDRY (V1 Trial)
Comment=Independent console interface
Exec="$BASE/launch-trial.sh"
Icon=applications-games
Terminal=false
Categories=Game;
StartupNotify=false
EOF
cat > "$APPS/otb-foundry-diagnostics-trial.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=OTB FOUNDRY — Run Diagnostics
Exec="$BASE/current/venv/bin/python" "$BASE/current/diagnostics.py" --foundry-dir "$BASE/current"
Icon=utilities-system-monitor
Terminal=true
Categories=System;
EOF
printf '\nInstalled %s. Open OTB FOUNDRY (V1 Trial) in KDE. Autostart stays OFF until commissioning.\n' "$DEST"
