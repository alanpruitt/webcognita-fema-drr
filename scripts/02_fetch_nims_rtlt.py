#!/usr/bin/env python3
import os, json, urllib.request

OUT = os.path.expanduser("~/webcognita-fema-drr/raw_ssot/rtlt/nims_rtlt_ssot.json")
os.makedirs(os.path.dirname(OUT), exist_ok=True)

SEED_RTLT = [
    {"id": "rtlt-508-1", "citation": "FEMA NIMS RTLT 508-1 — Type 1 Urban Search & Rescue Task Force", "roles": ["USAR-FIELD", "DRR-ADMIN", "EOC-OPS"], "info_type": "ResourceTyping", "text": "National US&R Response System Type 1 Task Force (70 personnel) structured for 24-hour collapsed-structure search, technical rescue, medical, canine, and hazmat operations under 44 CFR Part 208."},
    {"id": "rtlt-509-1", "citation": "FEMA NIMS RTLT 509-1 — Incident Management Team (Type 1 IMT)", "roles": ["EOC-OPS", "DRR-ADMIN"], "info_type": "ResourceTyping", "text": "All-Hazards Type 1 Incident Management Team qualified via NIMS Position Task Books (PTBs) to manage complex Type 1 incidents across Command, Operations, Planning, Logistics, and Finance/Administration."},
    {"id": "rtlt-drr-cred", "citation": "FEMA NIMS Qualification System (NQS) — Disaster Response Registry Credential Verification", "roles": ["DRR-ADMIN", "EOC-OPS", "USAR-FIELD"], "info_type": "RegistrySOP", "text": "NIMS Responder Qualification System requires verified identity, Authority Having Jurisdiction (AHJ) certification, completed Position Task Book (PTB), and current training prerequisites before deployment check-in (ICS-211)."},
    {"id": "rtlt-emac-pa", "citation": "FEMA PAPPG & EMAC — Mutual Aid & Disaster Response Registry Reimbursement Audit", "roles": ["PA-GRANT", "DRR-ADMIN"], "info_type": "PAPPGPolicy", "text": "To qualify for FEMA Public Assistance reimbursement under 44 CFR § 206.223, deployed registry personnel and typed resources require documented mission assignment, ICS-214 activity logs, and verified credential status."}
]

fetched = []
try:
    req = urllib.request.Request("https://rtlt.preptoolkit.fema.gov/Public/api/ResourceTypingDefinitions?$top=50", headers={"User-Agent": "Webcognita-DRR-SSoT/1.0", "Accept": "application/json"})
    data = json.loads(urllib.request.urlopen(req, timeout=20).read().decode("utf-8", errors="ignore"))
    items = data if isinstance(data, list) else data.get("value", data.get("items", []))
    for it in items[:50]:
        name = it.get("Name") or it.get("name") or ""
        desc = it.get("Description") or it.get("description") or it.get("CoreCapability") or ""
        rid = str(it.get("Identifier") or it.get("Id") or len(fetched))
        if name and desc:
            fetched.append({"id": f"rtlt-{rid}", "citation": f"FEMA NIMS RTLT {rid} — {name}", "roles": ["EOC-OPS", "DRR-ADMIN"], "info_type": "ResourceTyping", "text": f"{name}: {desc}"})
except Exception as e:
    print("Live RTLT API fallback engaged:", e)

combined = SEED_RTLT + fetched
json.dump(combined, open(OUT, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
print(f"Saved {len(combined)} NIMS RTLT & Registry SSoT units -> {OUT}")
