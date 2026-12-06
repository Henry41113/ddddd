#!/usr/bin/env bash
# Installation locale (Linux / macOS / WSL) : ./install.sh puis ./run.sh
set -euo pipefail
cd "$(dirname "$0")"
PY=${PYTHON:-python3}
"$PY" -c 'import sys; assert sys.version_info >= (3, 10), "Python 3.10+ requis"'
if [ -d .git ] && [ ! -f vendor/maigret/pyproject.toml ]; then
  echo "[*] Récupération du sous-module maigret…"
  git submodule update --init --depth 1 vendor/maigret || true
fi
[ -d .venv ] || "$PY" -m venv .venv
. .venv/bin/activate
python -m pip install -q --upgrade pip
pip install -q -r requirements.txt
if [ -f vendor/maigret/pyproject.toml ]; then
  echo "[*] Installation de maigret depuis vendor/maigret"
  pip install -q ./vendor/maigret
else
  echo "[*] Sous-module absent : installation de maigret depuis PyPI"
  pip install -q maigret
fi
echo "[+] Installé. Lance : ./run.sh"
