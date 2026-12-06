#!/usr/bin/env bash
# Webcognita LLC — FEMA Disaster Response Registry (DRR) 44 CFR SSoT Fetcher
set -euo pipefail
RAW_ECFR="$HOME/webcognita-fema-drr/raw_ssot/ecfr"
mkdir -p "$RAW_ECFR"
RAW_RTLT="$HOME/webcognita-fema-drr/raw_ssot/rtlt/nims_rtlt_ssot.json"

check_drr_age() {
  local NOW=$(date +%s)
  echo "=== Webcognita FEMA DRR SSoT Currency Audit (Offline) ==="
  local ECFR_COUNT=$(ls -1 "$RAW_ECFR"/*.xml 2>/dev/null | wc -l)
  if [ "$ECFR_COUNT" -gt 0 ]; then
    local NEWEST_ECFR=$(ls -1t "$RAW_ECFR"/*.xml | head -n 1)
    local ECFR_DAYS=$(( ( NOW - $(stat -c %Y "$NEWEST_ECFR") ) / 86400 ))
    echo "  [Title 44 CFR eCFR] ${ECFR_COUNT} XML files cached | Latest snapshot: ${ECFR_DAYS} days old ($(date -r "$NEWEST_ECFR" -u +%Y-%m-%d))"
  else
    echo "  [Title 44 CFR eCFR] MISSING — no cached XML files in $RAW_ECFR"
  fi
  if [ -f "$RAW_RTLT" ]; then
    local RTLT_DAYS=$(( ( NOW - $(stat -c %Y "$RAW_RTLT") ) / 86400 ))
    echo "  [FEMA NIMS RTLT]    Cached (${RTLT_DAYS} days old, $(date -r "$RAW_RTLT" -u +%Y-%m-%d))"
  else
    echo "  [FEMA NIMS RTLT]    MISSING — no cached nims_rtlt_ssot.json"
  fi
}

if [ "${1:-}" = "--check-only" ]; then
  check_drr_age
  exit 0
fi

check_drr_age
DATE_44=$(python3 -c 'import json,urllib.request; d=json.loads(urllib.request.urlopen("https://www.ecfr.gov/api/versioner/v1/titles.json").read()); print(next(t["up_to_date_as_of"] for t in d["titles"] if t["number"]==44))')
echo "=== Fetching eCFR Title 44 Parts (Snapshot: ${DATE_44}) ==="
for PART in 201 204 206 207 208; do
  echo "  -> Downloading 44 CFR Part ${PART}..."
  curl -fsSL --compressed "https://www.ecfr.gov/api/versioner/v1/full/${DATE_44}/title-44.xml?part=${PART}" -o "$RAW_ECFR/title44_part_${PART}.xml"
done
ls -lh "$RAW_ECFR"
