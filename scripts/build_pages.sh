#!/usr/bin/env bash
# Construit la version autonome (sans serveur) dans ./site, prête pour GitHub Pages.
set -euo pipefail
cd "$(dirname "$0")/.."
OUT=${1:-site}
rm -rf "$OUT" && mkdir -p "$OUT/static"
cp app/static/index.html app/static/manifest.webmanifest app/static/sw.js "$OUT/"
cp -r app/static/app.css app/static/app.js app/static/engine.js app/static/sites.json app/static/icons.svg app/static/icons "$OUT/static/"
touch "$OUT/.nojekyll"
echo "[+] Site autonome prêt dans $OUT/"
