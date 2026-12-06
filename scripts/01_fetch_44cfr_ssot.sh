#!/usr/bin/env bash
# Webcognita LLC — FEMA Disaster Response Registry (DRR) 44 CFR SSoT Fetcher
set -euo pipefail
RAW_ECFR="$HOME/webcognita-fema-drr/raw_ssot/ecfr"
mkdir -p "$RAW_ECFR"
DATE_44=$(python3 -c 'import json,urllib.request; d=json.loads(urllib.request.urlopen("https://www.ecfr.gov/api/versioner/v1/titles.json").read()); print(next(t["up_to_date_as_of"] for t in d["titles"] if t["number"]==44))')
echo "=== Fetching eCFR Title 44 Parts (Snapshot: ${DATE_44}) ==="
for PART in 201 204 206 207 208; do
  echo "  -> Downloading 44 CFR Part ${PART}..."
  curl -fsSL --compressed "https://www.ecfr.gov/api/versioner/v1/full/${DATE_44}/title-44.xml?part=${PART}" -o "$RAW_ECFR/title44_part_${PART}.xml"
done
ls -lh "$RAW_ECFR"
