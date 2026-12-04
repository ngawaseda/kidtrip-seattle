#!/usr/bin/env bash
# Build the course submission archive team162final.zip:
#   README.txt                (user guide)
#   DOC/team162report.pdf     (+ DOC/team162poster.pdf if present at docs/report/team162poster.pdf)
#   CODE/                     (minimal runnable package: scripts, web app, DB schema, shipped catalogue)
#
# Usage: bash scripts/package_final.sh            (run from the repo root)
# Prerequisite: web/frontend/dist built (cd web/frontend && npm run build) so the demo needs no Node.
set -euo pipefail

TEAM=162
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
STAGE="$(mktemp -d)"
PKG="$STAGE/team${TEAM}final"
mkdir -p "$PKG/DOC" "$PKG/CODE"

[ -f docs/report/team${TEAM}report.pdf ] || { echo "missing docs/report/team${TEAM}report.pdf"; exit 1; }
[ -d web/frontend/dist ] || { echo "missing web/frontend/dist (run npm run build)"; exit 1; }

cp README.txt "$PKG/README.txt"
cp docs/report/team${TEAM}report.pdf "$PKG/DOC/"
if [ -f docs/report/team${TEAM}poster.pdf ]; then
  cp docs/report/team${TEAM}poster.pdf "$PKG/DOC/"
else
  echo "WARNING: docs/report/team${TEAM}poster.pdf not found; add the poster to DOC/ before submitting"
fi

# --- CODE: only what is needed to run, reproduce and extend ---
C="$PKG/CODE"
cp README.md requirements.txt .env.example "$C/"
mkdir -p "$C/scripts" "$C/db" "$C/docs"
rsync -a --exclude '__pycache__' scripts/ "$C/scripts/"
rsync -a db/ "$C/db/"
cp docs/labels.md "$C/docs/"
rsync -a --exclude '__pycache__' --exclude node_modules web/ "$C/web/"

# data needed by the demo and by the scripts that run on shipped data
mkdir -p "$C/data/processed/explorer" "$C/data/processed/ml" "$C/data/raw/opendata"
cp data/processed/explorer/{pois_seattle.json,pois_wa.json,place_details.json.gz,merged_listings.json,category_groups.tsv,relevant_categories.tsv} "$C/data/processed/explorer/"
mkdir -p "$C/data/processed/relevant"
rsync -a data/processed/relevant/ "$C/data/processed/relevant/"   # pre-filtered businesses + seeds (script 23)
rsync -a --exclude 'wa_run*.log' --exclude 'predictions.csv' --exclude 'business_features.parquet' \
      --exclude 'poi_label_predictions.csv.gz' data/processed/ml/ "$C/data/processed/ml/"
rsync -a data/raw/opendata/ "$C/data/raw/opendata/"
mkdir -p "$C/project files"
cp "project files/kid_friendly_dining_wa.csv" "project files/kid-friendly-dining-sources.md" "$C/project files/"   # input of script 27

OUTZIP="$ROOT/team${TEAM}final.zip"
rm -f "$OUTZIP"
(cd "$PKG" && zip -qr "$OUTZIP" .)
echo "wrote $OUTZIP ($(du -h "$OUTZIP" | cut -f1))"
unzip -l "$OUTZIP" | tail -1
rm -rf "$STAGE"
