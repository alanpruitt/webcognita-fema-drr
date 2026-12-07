#!/usr/bin/env python3
"""
Webcognita LLC — FEMA DRR (44 CFR + NIMS RTLT) iiRDS 1.3 Graph, DAG & SKOS Compiler
===================================================================================
Upgrades the 208-unit FEMA Disaster Response Registry SSoT into a normative tekom
iiRDS 1.3 Directed Acyclic Graph (DAG) uniting:
  1. Normative iiRDS v1.3 Topic Classes (`iirds#Concept`, `iirds#Reference`, `iirds#Task`)
     mapped deterministically from Curriculum-as-Code (`Pattern / Rule / Solve`).
  2. Directed Acyclic Graph (`DAG`) containment & prerequisite edges (`iirds:is-part-of`,
     `dcterms:isPartOf`, `dcterms:hasPart`, `dcterms:requires`).
  3. Standalone Bilingual `W3C SKOS` (`en` + Norteño-Spanish `es-MX`) Concept nodes
     supporting FEMA Region 9 / ESF-15 (42 U.S.C. § 5151) & ADA Title II (28 CFR Part 35).
  4. Per-topic `W3C PROV-O` (`prov:value`) SHA-256 cryptographic provenance receipts
     and `iiRDS/H 1.3` uncompressed `mimetype` (`ZIP_STORED`) handover container.
"""
from __future__ import annotations

import datetime
import hashlib
import json
import os
from pathlib import Path
import re
from typing import Any, Dict, List, Set
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape
import zipfile

BASE = Path(__file__).resolve().parent.parent
RAW_ECFR = BASE / "raw_ssot" / "ecfr"
RTLT_JSON = BASE / "raw_ssot" / "rtlt" / "nims_rtlt_ssot.json"
PWA_OUT = BASE / "pwa" / "drr_corpus.json"
IIRDS_OUT = BASE / "build" / "webcognita_fema_drr_v1.iirds"
IIRDS_SPEC_VERSION = "1.3"

IIRDS_NS = "http://iirds.tekom.de/iirds#"
SKOS_NS = "http://www.w3.org/2004/02/skos/core#"
PROV_NS = "http://www.w3.org/ns/prov#"
DCTERMS_NS = "http://purl.org/dc/terms/"
WC_NS = "https://webcognita.com/iirds/domain/fema-drr#"
TOPIC_BASE = "https://webcognita.com/iirds/fema-drr#"

PART_ROLES: Dict[str, List[str]] = {
    "201": ["PA-GRANT", "EOC-OPS"],
    "204": ["PA-GRANT", "EOC-OPS"],
    "206": ["PA-GRANT", "EOC-OPS", "DRR-ADMIN"],
    "207": ["PA-GRANT"],
    "208": ["USAR-FIELD", "DRR-ADMIN", "EOC-OPS"],
}

MODULES: Dict[str, Dict[str, str]] = {
    "201": {
        "uri": "urn:webcognita:fema-drr:module:44cfr-part-201",
        "title": "44 CFR Part 201 — Stafford Act Hazard Mitigation Planning",
        "skos": "https://webcognita.com/skos/stafford-act-mitigation",
    },
    "204": {
        "uri": "urn:webcognita:fema-drr:module:44cfr-part-204",
        "title": "44 CFR Part 204 — Fire Management Assistance Grant (FMAG) Program",
        "skos": "https://webcognita.com/skos/fema-fire-management-204",
    },
    "206": {
        "uri": "urn:webcognita:fema-drr:module:44cfr-part-206",
        "title": "44 CFR Part 206 — Federal Disaster Assistance & Public Assistance Eligibility",
        "skos": "https://webcognita.com/skos/fema-public-assistance-206",
    },
    "207": {
        "uri": "urn:webcognita:fema-drr:module:44cfr-part-207",
        "title": "44 CFR Part 207 — Disaster Assistance Management Costs",
        "skos": "https://webcognita.com/skos/fema-management-costs-207",
    },
    "208": {
        "uri": "urn:webcognita:fema-drr:module:44cfr-part-208",
        "title": "44 CFR Part 208 — National Urban Search and Rescue (US&R) Response System",
        "skos": "https://webcognita.com/skos/usar-part-208",
    },
    "NIMS": {
        "uri": "urn:webcognita:fema-drr:module:nims-rtlt-nqs",
        "title": "FEMA NIMS Resource Typing (RTLT), Qualification (NQS) & ICS-211 Check-In",
        "skos": "https://webcognita.com/skos/nims-rtlt-ics211",
    },
}

SKOS_CONCEPTS: List[Dict[str, Any]] = [
    {
        "uri": "https://webcognita.com/skos/stafford-act-mitigation",
        "en": "Stafford Act Hazard Mitigation Planning (44 CFR Part 201)",
        "es": "Planificación de Mitigación de Riesgos Ley Stafford (44 CFR Parte 201)",
        "alt_en": ["HMGP", "Tribal Mitigation Plan", "Local Mitigation Plan", "42 U.S.C. 5165"],
        "alt_es": ["Mitigación de Peligros", "Plan Estatal y Tribal de Mitigación", "Subvención HMGP"],
    },
    {
        "uri": "https://webcognita.com/skos/fema-fire-management-204",
        "en": "Fire Management Assistance Grant Program (44 CFR Part 204)",
        "es": "Programa de Subvenciones para Manejo de Incendios (44 CFR Parte 204)",
        "alt_en": ["FMAG", "Wildfire Suppression Cost Share", "Fire Declaration"],
        "alt_es": ["Incendios Forestales", "Asistencia contra Incendios FMAG"],
    },
    {
        "uri": "https://webcognita.com/skos/fema-public-assistance-206",
        "en": "Federal Disaster Assistance and Public Assistance Eligibility (44 CFR Part 206)",
        "es": "Asistencia Pública Federal por Desastre y Elegibilidad (44 CFR Parte 206)",
        "alt_en": ["44 CFR 206.223 Eligible Work", "Emergency Work", "Disaster Declaration", "Reimbursement"],
        "alt_es": ["Asistencia Pública", "Trabajo Elegible", "Reembolso por Desastre", "Declaración de Emergencia"],
    },
    {
        "uri": "https://webcognita.com/skos/fema-management-costs-207",
        "en": "Disaster Grant Management Costs and Indirect Administration (44 CFR Part 207)",
        "es": "Costos de Gestión y Administración de Subvenciones por Desastre (44 CFR Parte 207)",
        "alt_en": ["HMGP Management Costs", "PA Administrative Allowance", "Subrecipient Cost Accounting"],
        "alt_es": ["Costos Administrativos", "Contabilidad de Subvenciones"],
    },
    {
        "uri": "https://webcognita.com/skos/usar-part-208",
        "en": "National Urban Search and Rescue Response System (44 CFR Part 208)",
        "es": "Sistema Nacional de Búsqueda y Rescate Urbano US&R (44 CFR Parte 208)",
        "alt_en": ["US&R Task Force", "Collapsed Structure Rescue", "Sponsoring Agency Cooperative Agreement"],
        "alt_es": ["Búsqueda y Rescate Urbano", "Fuerza de Tarea USAR", "Rescate Técnico"],
    },
    {
        "uri": "https://webcognita.com/skos/nims-rtlt-ics211",
        "en": "FEMA NIMS Resource Typing (RTLT), PTB Qualification, and ICS-211 Check-In",
        "es": "Tipificación de Recursos FEMA NIMS (RTLT), Credenciales PTB y Registro ICS-211",
        "alt_en": ["ICS-211 Check-In", "Position Task Book", "NQS Credential Verification", "EMAC Mutual Aid"],
        "alt_es": ["Credenciales de Emergencia", "Registro de Campo ICS-211", "Ayuda Mutua EMAC"],
    },
    {
        "uri": "https://webcognita.com/skos/ada-title-ii",
        "en": "Accessible & Bilingual Emergency Public Information (ESF-15 / 42 U.S.C. 5151 / ADA Title II)",
        "es": "Información Pública de Emergencia Accesible y Bilingüe (ESF-15 / ADA Título II / WCAG 2.2 AA)",
        "alt_en": ["28 CFR Part 35", "WCAG 2.2 AA 9:1 Contrast", "Nondiscrimination in Disaster Assistance"],
        "alt_es": ["Accesibilidad Digital ADA", "Contraste 9 a 1", "Comunicación Bilingüe de Crisis"],
    },
]


def load_base_records() -> List[Dict[str, Any]]:
    """Load 208 canonical SSoT units from raw_ssot XML/JSON if available, else from pwa/drr_corpus.json."""
    records: List[Dict[str, Any]] = []
    if RAW_ECFR.is_dir():
        for fn in sorted(os.listdir(RAW_ECFR)):
            m = re.match(r"title44_part_(\d+)\.xml$", fn)
            if not m:
                continue
            part = m.group(1)
            root = ET.parse(RAW_ECFR / fn).getroot()
            for div8 in root.findall(".//DIV8"):
                sec = div8.attrib.get("N", "").strip()
                head_el = div8.find("HEAD")
                head = "".join(head_el.itertext()).strip() if head_el is not None else f"44 CFR § {sec}"
                body = " ".join(" ".join(p.itertext()).strip() for p in div8.findall(".//P"))
                body = re.sub(r"\s+", " ", body).strip()
                if not body:
                    continue
                records.append(
                    {
                        "id": f"44cfr-{sec}",
                        "citation": f"44 CFR {head}",
                        "title": head,
                        "part": part,
                        "roles": PART_ROLES.get(part, ["EOC-OPS"]),
                        "info_type": "44CFRMandate",
                        "text": body,
                    }
                )
        if RTLT_JSON.is_file():
            for r in json.loads(RTLT_JSON.read_text(encoding="utf-8")):
                records.append(
                    {
                        "id": r["id"],
                        "citation": r["citation"],
                        "title": r["citation"],
                        "part": "NIMS",
                        "roles": r["roles"],
                        "info_type": r["info_type"],
                        "text": r["text"],
                    }
                )
        return records

    if PWA_OUT.is_file():
        existing = json.loads(PWA_OUT.read_text(encoding="utf-8"))
        for r in existing.get("records", []):
            records.append(
                {
                    "id": r["id"],
                    "citation": r["citation"],
                    "title": r.get("title", r["citation"]),
                    "part": r.get("part", "NIMS"),
                    "roles": r.get("roles", ["EOC-OPS"]),
                    "info_type": r.get("info_type", "44CFRMandate"),
                    "text": r["text"],
                }
            )
        return records

    raise FileNotFoundError(f"Neither {RAW_ECFR} nor {PWA_OUT} found.")


def classify_cac_and_iirds(rec: Dict[str, Any]) -> tuple[str, str]:
    """Deterministically maps FEMA DRR records onto CaC (Pattern/Rule/Solve) and normative iiRDS 1.3 classes."""
    it = rec["info_type"]
    title_l = rec["title"].lower()
    rid = rec["id"]

    if it == "RegistrySOP":
        return "Solve", "Task"
    if it == "ResourceTyping":
        return "Pattern", "Concept"
    if it == "PAPPGPolicy":
        return "Solve", "Task"

    # 44 CFR statutory sections
    if any(k in title_l for k in ("purpose", "definitions", "general", "scope", "policy", "overview")) or rid.endswith(
        (".1", ".2")
    ):
        return "Pattern", "Concept"
    if any(
        k in title_l
        for k in (
            "procedure",
            "application",
            "submittal",
            "submission",
            "check-in",
            "appeal",
            "audit",
            "reporting",
            "closeout",
            "reimbursement",
            "request",
            "activation",
        )
    ):
        return "Solve", "Task"
    return "Rule", "Reference"


def enrich_records_as_dag(records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Computes acyclic prerequisite edges (`requires`), module containment (`is_part_of`), SKOS links & SHA-256."""
    id_order = {r["id"]: idx for idx, r in enumerate(records)}
    valid_ids: Set[str] = set(id_order.keys())

    # Foundational anchor per part (Definitions or Purpose)
    part_anchors: Dict[str, List[str]] = {}
    for p_code in ("201", "204", "206", "207", "208"):
        anchors = [cid for cid in (f"44cfr-{p_code}.1", f"44cfr-{p_code}.2") if cid in valid_ids]
        part_anchors[p_code] = anchors

    sec_ref_re = re.compile(r"§+\s*(\d{3}\.\d+[a-zA-Z0-9\-]*)")

    for idx, r in enumerate(records):
        rid = r["id"]
        part = str(r.get("part", "NIMS"))
        archetype, iirds_cls = classify_cac_and_iirds(r)
        r["cac_archetype"] = archetype
        r["iirds_type"] = iirds_cls

        mod_cfg = MODULES.get(part, MODULES["NIMS"])
        skos_list = [mod_cfg["skos"]]
        txt_low = r["text"].lower()
        if any(k in txt_low for k in ("nondiscrimination", "public information", "warning", "communication", "accessible", "english")):
            skos_list.append("https://webcognita.com/skos/ada-title-ii")
        if part == "NIMS" and "208" in txt_low:
            skos_list.append("https://webcognita.com/skos/usar-part-208")
        if part == "NIMS" and "206.223" in txt_low:
            skos_list.append("https://webcognita.com/skos/fema-public-assistance-206")
        r["skos_concepts"] = list(dict.fromkeys(skos_list))

        # Build acyclic `requires` edges (strictly pointing to earlier/foundational nodes to guarantee a DAG)
        reqs: List[str] = []
        for m in sec_ref_re.finditer(r["text"]):
            cand = f"44cfr-{m.group(1)}"
            if cand in valid_ids and cand != rid and id_order[cand] < idx:
                reqs.append(cand)

        # Explicit NIMS -> 44 CFR / RTLT operational prerequisites
        if rid == "rtlt-508-1" and "44cfr-208.1" in valid_ids:
            reqs.extend([c for c in ("44cfr-208.1", "44cfr-208.2") if c in valid_ids])
        elif rid == "rtlt-509-1" and "rtlt-508-1" in valid_ids:
            reqs.append("rtlt-508-1")
        elif rid == "rtlt-drr-cred":
            reqs.extend([c for c in ("rtlt-509-1", "44cfr-208.33") if c in valid_ids])
        elif rid == "rtlt-emac-pa":
            reqs.extend([c for c in ("44cfr-206.223", "rtlt-drr-cred") if c in valid_ids])

        # Fallback to Part Definitions/Purpose anchor so substantive Rules & Tasks remain grounded in their Part Concept
        if not reqs and part in part_anchors:
            for anc in part_anchors[part]:
                if anc != rid and id_order[anc] < idx:
                    reqs.append(anc)

        dedup_reqs = list(dict.fromkeys(reqs))[:4]
        r["relations"] = {
            "is_part_of": mod_cfg["uri"],
            "requires": dedup_reqs,
        }
        canonical_payload = f"{rid}|{r['citation']}|{iirds_cls}|{r['text']}".encode("utf-8")
        r["prov_sha256"] = hashlib.sha256(canonical_payload).hexdigest()

    return records


def main() -> None:
    records = enrich_records_as_dag(load_base_records())
    now_iso = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    module_members: Dict[str, List[str]] = {k: [] for k in MODULES}
    for r in records:
        p = str(r.get("part", "NIMS"))
        module_members.setdefault(p if p in MODULES else "NIMS", []).append(r["id"])

    modules_summary = [
        {
            "part": p_key,
            "uri": m_cfg["uri"],
            "title": m_cfg["title"],
            "iirds_type": "Concept",
            "cac_archetype": "Pattern",
            "skos_concept": m_cfg["skos"],
            "topic_count": len(module_members.get(p_key, [])),
        }
        for p_key, m_cfg in MODULES.items()
    ]

    PWA_OUT.parent.mkdir(parents=True, exist_ok=True)
    corpus_payload = {
        "brand": "Webcognita LLC",
        "iirds_version": IIRDS_SPEC_VERSION,
        "generated_utc": now_iso,
        "source": "Webcognita LLC FEMA DRR SSoT (Normative iiRDS 1.3 DAG + W3C SKOS en/es-MX + W3C PROV-O)",
        "count": len(records),
        "skos_concepts": SKOS_CONCEPTS,
        "modules": modules_summary,
        "records": records,
    }
    corpus_json_str = json.dumps(corpus_payload, indent=2, ensure_ascii=False) + "\n"
    PWA_OUT.write_text(corpus_json_str, encoding="utf-8")

    # Build META-INF/metadata.rdf & META-INF/metadata.jsonld
    rdf_lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"',
        f'         xmlns:rdfs="http://www.w3.org/2000/01/rdf-schema#"',
        f'         xmlns:skos="{SKOS_NS}"',
        f'         xmlns:iirds="{IIRDS_NS}"',
        f'         xmlns:dcterms="{DCTERMS_NS}"',
        f'         xmlns:prov="{PROV_NS}"',
        f'         xmlns:wc="{WC_NS}">',
        '  <iirds:Package rdf:about="urn:webcognita:fema-drr:v1.3">',
        '    <iirds:title>Webcognita FEMA Disaster Response Registry (DRR) Intelligent Information Package</iirds:title>',
        f'    <iirds:iiRDSVersion>{IIRDS_SPEC_VERSION}</iirds:iiRDSVersion>',
        f'    <iirds:dateOfCreation>{now_iso}</iirds:dateOfCreation>',
        '    <dcterms:creator>Webcognita LLC (UEI: EZ34U9KNJA17 | CAGE: 4ZCN6 | City of Yuma #SERV-053311-12-2026)</dcterms:creator>',
        '    <wc:publisher>Webcognita LLC (UEI: EZ34U9KNJA17 | CAGE: 4ZCN6)</wc:publisher>',
        f'    <wc:totalTopicNodes>{len(records)}</wc:totalTopicNodes>',
        '  </iirds:Package>',
    ]

    jsonld_graph: List[Dict[str, Any]] = [
        {
            "@id": "urn:webcognita:fema-drr:v1.3",
            "@type": "iirds:Package",
            "iirds:title": "Webcognita FEMA Disaster Response Registry (DRR) Intelligent Information Package",
            "iirds:iiRDSVersion": IIRDS_SPEC_VERSION,
            "iirds:dateOfCreation": now_iso,
            "dcterms:creator": "Webcognita LLC (UEI: EZ34U9KNJA17 | CAGE: 4ZCN6 | City of Yuma #SERV-053311-12-2026)",
            "wc:totalTopicNodes": len(records),
        }
    ]

    # 1. Emit Standalone Bilingual W3C SKOS Concepts (en + Norteño-Spanish es-MX)
    for sc in SKOS_CONCEPTS:
        rdf_lines.append(f'  <skos:Concept rdf:about="{escape(sc["uri"])}">')
        rdf_lines.append(f'    <skos:prefLabel xml:lang="en">{escape(sc["en"])}</skos:prefLabel>')
        rdf_lines.append(f'    <skos:prefLabel xml:lang="es-MX">{escape(sc["es"])}</skos:prefLabel>')
        for a_en in sc.get("alt_en", []):
            rdf_lines.append(f'    <skos:altLabel xml:lang="en">{escape(a_en)}</skos:altLabel>')
        for a_es in sc.get("alt_es", []):
            rdf_lines.append(f'    <skos:altLabel xml:lang="es-MX">{escape(a_es)}</skos:altLabel>')
        rdf_lines.append("  </skos:Concept>")

        jsonld_graph.append(
            {
                "@id": sc["uri"],
                "@type": "skos:Concept",
                "skos:prefLabel": [
                    {"@value": sc["en"], "@language": "en"},
                    {"@value": sc["es"], "@language": "es-MX"},
                ],
                "skos:altLabel": [
                    *[{"@value": a, "@language": "en"} for a in sc.get("alt_en", [])],
                    *[{"@value": a, "@language": "es-MX"} for a in sc.get("alt_es", [])],
                ],
            }
        )

    # 2. Emit Parent Module Concept Containers (`dcterms:hasPart` DAG roots)
    for p_key, m_cfg in MODULES.items():
        members = module_members.get(p_key, [])
        rdf_lines.extend(
            [
                f'  <iirds:Topic rdf:about="{escape(m_cfg["uri"])}">',
                f'    <iirds:title>{escape(m_cfg["title"])}</iirds:title>',
                f'    <iirds:has-topic-type rdf:resource="{IIRDS_NS}Concept"/>',
                f'    <iirds:relates-to-concept rdf:resource="{escape(m_cfg["skos"])}"/>',
            ]
        )
        for child_id in members:
            rdf_lines.append(f'    <dcterms:hasPart rdf:resource="{escape(TOPIC_BASE + child_id)}"/>')
        rdf_lines.append("  </iirds:Topic>")

        jsonld_graph.append(
            {
                "@id": m_cfg["uri"],
                "@type": "iirds:Topic",
                "iirds:title": m_cfg["title"],
                "iirds:has-topic-type": f"{IIRDS_NS}Concept",
                "wc:cacArchetype": "Pattern",
                "iirds:relates-to-concept": [m_cfg["skos"]],
                "dcterms:hasPart": [f"{TOPIC_BASE}{cid}" for cid in members],
            }
        )

    # 3. Emit 208 Enriched Regulatory / Operational Topic Nodes with DAG Relations & PROV-O SHA-256
    for r in records:
        iri = f"{TOPIC_BASE}{r['id']}"
        iirds_cls = r["iirds_type"]
        rels = r["relations"]
        rdf_lines.extend(
            [
                f'  <iirds:Topic rdf:about="{escape(iri)}">',
                f'    <iirds:title>{escape(r["citation"])}</iirds:title>',
                f'    <rdfs:label>{escape(r["citation"])}</rdfs:label>',
                f'    <iirds:has-topic-type rdf:resource="{IIRDS_NS}{escape(iirds_cls)}"/>',
                f'    <iirds:has-information-type rdf:resource="{WC_NS}InfoType_{escape(r["info_type"])}"/>',
                f'    <wc:cacArchetype>{escape(r["cac_archetype"])}</wc:cacArchetype>',
                f'    <iirds:is-part-of rdf:resource="{escape(rels["is_part_of"])}"/>',
                f'    <dcterms:isPartOf rdf:resource="{escape(rels["is_part_of"])}"/>',
                f'    <prov:value>sha256:{r["prov_sha256"]}</prov:value>',
            ]
        )
        for req_id in rels.get("requires", []):
            rdf_lines.append(f'    <dcterms:requires rdf:resource="{escape(TOPIC_BASE + req_id)}"/>')
        for sk_uri in r.get("skos_concepts", []):
            rdf_lines.append(f'    <iirds:relates-to-concept rdf:resource="{escape(sk_uri)}"/>')
        for role in r["roles"]:
            rdf_lines.append(f'    <wc:applicableEmergencyRole rdf:resource="{WC_NS}Role_{escape(role)}"/>')
        rdf_lines.append("  </iirds:Topic>")

        jsonld_graph.append(
            {
                "@id": iri,
                "@type": "iirds:Topic",
                "iirds:title": r["citation"],
                "skos:prefLabel": {"@value": r["citation"], "@language": "en"},
                "iirds:has-topic-type": f"iirds:{iirds_cls}",
                "iirds:has-information-type": f"wc:InfoType_{r['info_type']}",
                "wc:cacArchetype": r["cac_archetype"],
                "iirds:is-part-of": rels["is_part_of"],
                "dcterms:requires": [f"{TOPIC_BASE}{req_id}" for req_id in rels.get("requires", [])],
                "iirds:relates-to-concept": r.get("skos_concepts", []),
                "wc:applicableEmergencyRole": [f"wc:Role_{role}" for role in r["roles"]],
                "prov:value": f"sha256:{r['prov_sha256']}",
            }
        )

    rdf_lines.append("</rdf:RDF>")

    IIRDS_OUT.parent.mkdir(parents=True, exist_ok=True)
    checksums: Dict[str, str] = {}
    with zipfile.ZipFile(IIRDS_OUT, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("mimetype", b"application/iirds+zip", compress_type=zipfile.ZIP_STORED)

        c_bytes = corpus_json_str.encode("utf-8")
        zf.writestr("content/drr_corpus.json", c_bytes)
        checksums["content/drr_corpus.json"] = hashlib.sha256(c_bytes).hexdigest()

        rdf_bytes = ("\n".join(rdf_lines) + "\n").encode("utf-8")
        ET.fromstring(rdf_bytes)
        zf.writestr("META-INF/metadata.rdf", rdf_bytes)
        checksums["META-INF/metadata.rdf"] = hashlib.sha256(rdf_bytes).hexdigest()

        jld_bytes = (
            json.dumps(
                {
                    "@context": {
                        "iirds": IIRDS_NS,
                        "skos": SKOS_NS,
                        "dcterms": DCTERMS_NS,
                        "prov": PROV_NS,
                        "wc": WC_NS,
                    },
                    "@graph": jsonld_graph,
                },
                indent=2,
                ensure_ascii=False,
            )
            + "\n"
        ).encode("utf-8")
        zf.writestr("META-INF/metadata.jsonld", jld_bytes)
        checksums["META-INF/metadata.jsonld"] = hashlib.sha256(jld_bytes).hexdigest()

        dag_edge_count = sum(1 + len(r["relations"].get("requires", [])) for r in records)
        handover_bytes = (
            json.dumps(
                {
                    "standard": "iiRDS/H 1.3 Handover Manifest",
                    "generated_utc": now_iso,
                    "package_iri": "urn:webcognita:fema-drr:v1.3",
                    "graph_metrics": {
                        "topic_units": len(records),
                        "module_containers": len(MODULES),
                        "skos_concepts_bilingual_en_es_mx": len(SKOS_CONCEPTS),
                        "dag_edges_total": dag_edge_count,
                    },
                    "files": checksums,
                },
                indent=2,
            )
            + "\n"
        ).encode("utf-8")
        zf.writestr("META-INF/handover-sha256.json", handover_bytes)

    pkg_sha = hashlib.sha256(IIRDS_OUT.read_bytes()).hexdigest()
    Path(str(IIRDS_OUT) + ".sha256").write_text(f"{pkg_sha}  {IIRDS_OUT.name}\n", encoding="utf-8")
    print(
        f"Compiled iiRDS {IIRDS_SPEC_VERSION} DAG package: {len(records)} units, "
        f"{len(MODULES)} modules, {len(SKOS_CONCEPTS)} bilingual SKOS concepts -> {IIRDS_OUT}"
    )


if __name__ == "__main__":
    main()
