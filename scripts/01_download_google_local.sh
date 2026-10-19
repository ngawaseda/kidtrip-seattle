#!/usr/bin/env bash
# Download the Washington files of Google Local Data (2021), UCSD McAuley Lab.
# Full review file is large (16.5M reviews); the download can take a while.
# Usage: bash scripts/01_download_google_local.sh
set -euo pipefail
BASE="https://mcauleylab.ucsd.edu/public_datasets/gdrive/googlelocal"
OUT="data/raw/google_local"
mkdir -p "$OUT"
for f in meta-Washington.json.gz review-Washington.json.gz; do
  if [ -s "$OUT/$f" ]; then
    echo "already have $f, skipping"
  else
    echo "downloading $f ..."
    curl -L --fail --retry 3 -C - -o "$OUT/$f" "$BASE/$f"
  fi
done
ls -lh "$OUT"
