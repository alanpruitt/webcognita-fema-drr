#!/usr/bin/env python3
"""Webcognita LLC — FEMA DRR (44 CFR + NIMS RTLT) iiRDS 1.3 Compiler"""
import os, re, json, zipfile, hashlib, datetime
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape

BASE = os.path.expanduser("~/webcognita-fema-drr")
RAW_ECFR = os.path.join(BASE, "raw_ssot", "ecfr")
PWA_OUT = os.path.join(BASE, "pwa", "drr_corpus.json")
IIRDS_OUT = os.path.join(BASE, "build", "webcognita_fema_drr_v1.iirds")
IIRDS_SPEC_VERSION = "1.3"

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

now_iso = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
os.makedirs(os.path.dirname(PWA_OUT), exist_ok=True)
corpus_json_str = json.dumps({
    "brand": "Webcognita LLC",
    "iirds_version": IIRDS_SPEC_VERSION,
    "generated_utc": now_iso,
    "source": "Webcognita LLC FEMA DRR SSoT",
    "count": len(records),
    "records": records
}, indent=2, ensure_ascii=False)
open(PWA_OUT, "w", encoding="utf-8").write(corpus_json_str)

rdf_lines = [
    '<?xml version="1.0" encoding="UTF-8"?>',
    '<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"',
    '         xmlns:rdfs="http://www.w3.org/2000/01/rdf-schema#"',
    '         xmlns:skos="http://www.w3.org/2004/02/skos/core#"',
    '         xmlns:iirds="http://iirds.tekom.de/iirds#"',
    '         xmlns:wc="https://webcognita.com/iirds/domain/fema-drr#">',
    '  <iirds:Package rdf:about="urn:webcognita:fema-drr:v1.3">',
    '    <iirds:title>Webcognita FEMA Disaster Response Registry (DRR) Intelligent Information Package</iirds:title>',
    f'    <iirds:iiRDSVersion>{IIRDS_SPEC_VERSION}</iirds:iiRDSVersion>',
    f'    <iirds:dateOfCreation>{now_iso}</iirds:dateOfCreation>',
    '    <wc:publisher>Webcognita LLC (UEI: EZ34U9KNJA17 | CAGE: 4ZCN6)</wc:publisher>',
    '  </iirds:Package>'
]
jsonld_graph = [{
    "@id": "urn:webcognita:fema-drr:v1.3",
    "@type": "iirds:Package",
    "iirds:title": "Webcognita FEMA Disaster Response Registry (DRR) Intelligent Information Package",
    "iirds:iiRDSVersion": IIRDS_SPEC_VERSION,
    "iirds:dateOfCreation": now_iso
}]

for r in records:
    iri = f"https://webcognita.com/iirds/fema-drr#{r['id']}"
    role_tags = "\n".join(f'    <wc:applicableEmergencyRole rdf:resource="https://webcognita.com/iirds/domain/fema-drr#Role_{escape(role)}"/>' for role in r["roles"])
    rdf_lines.extend([
        f'  <iirds:Topic rdf:about="{escape(iri)}">',
        f'    <rdfs:label>{escape(r["citation"])}</rdfs:label>',
        f'    <skos:prefLabel xml:lang="en">{escape(r["citation"])}</skos:prefLabel>',
        f'    <iirds:has-information-type rdf:resource="https://webcognita.com/iirds/domain/fema-drr#InfoType_{escape(r["info_type"])}"/>',
        role_tags,
        '  </iirds:Topic>'
    ])
    jsonld_graph.append({
        "@id": iri,
        "@type": "iirds:Topic",
        "skos:prefLabel": {"@value": r["citation"], "@language": "en"},
        "iirds:has-information-type": f"wc:InfoType_{r['info_type']}",
        "wc:applicableEmergencyRole": [f"wc:Role_{role}" for role in r["roles"]]
    })
rdf_lines.append('</rdf:RDF>')

os.makedirs(os.path.dirname(IIRDS_OUT), exist_ok=True)
checksums = {}
with zipfile.ZipFile(IIRDS_OUT, "w", zipfile.ZIP_DEFLATED) as zf:
    zf.writestr("mimetype", b"application/iirds+zip", compress_type=zipfile.ZIP_STORED)
    c_bytes = corpus_json_str.encode("utf-8")
    zf.writestr("content/drr_corpus.json", c_bytes)
    checksums["content/drr_corpus.json"] = hashlib.sha256(c_bytes).hexdigest()

    rdf_bytes = "\n".join(rdf_lines).encode("utf-8")
    zf.writestr("META-INF/metadata.rdf", rdf_bytes)
    checksums["META-INF/metadata.rdf"] = hashlib.sha256(rdf_bytes).hexdigest()

    jld_bytes = json.dumps({
        "@context": {
            "iirds": "http://iirds.tekom.de/iirds#",
            "skos": "http://www.w3.org/2004/02/skos/core#",
            "wc": "https://webcognita.com/iirds/domain/fema-drr#"
        },
        "@graph": jsonld_graph
    }, indent=2, ensure_ascii=False).encode("utf-8")
    zf.writestr("META-INF/metadata.jsonld", jld_bytes)
    checksums["META-INF/metadata.jsonld"] = hashlib.sha256(jld_bytes).hexdigest()

    handover_bytes = json.dumps({
        "standard": "iiRDS/H 1.3 Handover Manifest",
        "generated_utc": now_iso,
        "package_iri": "urn:webcognita:fema-drr:v1.3",
        "files": checksums
    }, indent=2).encode("utf-8")
    zf.writestr("META-INF/handover-sha256.json", handover_bytes)

pkg_sha = hashlib.sha256(open(IIRDS_OUT, "rb").read()).hexdigest()
open(IIRDS_OUT + ".sha256", "w", encoding="utf-8").write(f"{pkg_sha}  {os.path.basename(IIRDS_OUT)}\n")
print(f"Compiled iiRDS {IIRDS_SPEC_VERSION} package with {len(records)} units -> {IIRDS_OUT}")
