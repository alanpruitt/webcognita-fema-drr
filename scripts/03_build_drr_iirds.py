#!/usr/bin/env python3
import os, re, json, zipfile, datetime
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape

BASE = os.path.expanduser("~/webcognita-fema-drr")
RAW_ECFR = os.path.join(BASE, "raw_ssot", "ecfr")
PWA_OUT = os.path.join(BASE, "pwa", "drr_corpus.json")
IIRDS_OUT = os.path.join(BASE, "build", "webcognita_fema_drr_v1.iirds")

PART_ROLES = {
    "201": ["PA-GRANT", "EOC-OPS"],
    "204": ["PA-GRANT", "EOC-OPS"],
    "206": ["PA-GRANT", "EOC-OPS", "DRR-ADMIN"],
    "207": ["PA-GRANT"],
    "208": ["USAR-FIELD", "DRR-ADMIN", "EOC-OPS"],
}

records = []
for fn in sorted(os.listdir(RAW_ECFR)):
    m = re.match(r"title44_part_(\d+)\.xml$", fn)
    if not m: continue
    part = m.group(1)
    root = ET.parse(os.path.join(RAW_ECFR, fn)).getroot()
    for div8 in root.findall(".//DIV8"):
        sec = div8.attrib.get("N", "").strip()
        head = "".join(div8.find("HEAD").itertext()).strip() if div8.find("HEAD") is not None else f"44 CFR § {sec}"
        body = " ".join(" ".join(p.itertext()).strip() for p in div8.findall(".//P"))
        body = re.sub(r"\s+", " ", body).strip()
        if not body: continue
        records.append({
            "id": f"44cfr-{sec}",
            "citation": f"44 CFR {head}",
            "title": head,
            "part": part,
            "roles": PART_ROLES.get(part, ["EOC-OPS"]),
            "info_type": "44CFRMandate",
            "text": body
        })

rtlt_p = os.path.join(BASE, "raw_ssot", "rtlt", "nims_rtlt_ssot.json")
if os.path.exists(rtlt_p):
    for r in json.load(open(rtlt_p, encoding="utf-8")):
        records.append({"id": r["id"], "citation": r["citation"], "title": r["citation"], "part": "NIMS", "roles": r["roles"], "info_type": r["info_type"], "text": r["text"]})

os.makedirs(os.path.dirname(PWA_OUT), exist_ok=True)
json.dump({"generated_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(), "source": "Webcognita LLC FEMA DRR SSoT", "records": records}, open(PWA_OUT, "w", encoding="utf-8"), indent=2, ensure_ascii=False)

rdf_items = "\n".join(f'  <iirds:Topic rdf:about="https://webcognita.com/iirds/fema-drr#{escape(r["id"])}"><rdfs:label>{escape(r["citation"])}</rdfs:label><iirds:has-information-type rdf:resource="https://webcognita.com/iirds/domain/fema-drr#InfoType_{escape(r["info_type"])}"/></iirds:Topic>' for r in records)
rdf = f'<?xml version="1.0" encoding="UTF-8"?>\n<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#" xmlns:rdfs="http://www.w3.org/2000/01/rdf-schema#" xmlns:iirds="http://iirds.tekom.de/iirds#">\n{rdf_items}\n</rdf:RDF>\n'

os.makedirs(os.path.dirname(IIRDS_OUT), exist_ok=True)
with zipfile.ZipFile(IIRDS_OUT, "w", zipfile.ZIP_DEFLATED) as zf:
    zf.writestr("mimetype", "application/iirds+zip", compress_type=zipfile.ZIP_STORED)
    zf.writestr("META-INF/metadata.rdf", rdf)
    zf.writestr("content/drr_corpus.json", open(PWA_OUT, encoding="utf-8").read())

print(f"Compiled {len(records)} 44 CFR sections -> {PWA_OUT} & {IIRDS_OUT}")
