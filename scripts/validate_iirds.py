#!/usr/bin/env python3
"""Webcognita LLC — Deterministic iiRDS 1.3 Container & RDF/JSON-LD Validator"""
import sys, os, json, zipfile, hashlib
import xml.etree.ElementTree as ET

def validate_iirds(path):
    errors = []
    if not os.path.exists(path):
        return [f"Missing archive: {path}"]
    with zipfile.ZipFile(path, "r") as zf:
        infos = zf.infolist()
        if not infos:
            return ["Empty ZIP archive"]
        first = infos[0]
        if first.filename != "mimetype":
            errors.append(f"First ZIP entry must be 'mimetype', found '{first.filename}'")
        if first.compress_type != zipfile.ZIP_STORED:
            errors.append("Entry 'mimetype' must be uncompressed (ZIP_STORED)")
        mt = zf.read("mimetype").decode("utf-8", errors="replace").strip()
        if mt != "application/iirds+zip":
            errors.append(f"Invalid mimetype '{mt}' (expected 'application/iirds+zip')")

        names = set(zf.namelist())
        for req in ("META-INF/metadata.rdf", "META-INF/metadata.jsonld", "META-INF/handover-sha256.json"):
            if req not in names:
                errors.append(f"Missing required metadata artifact: {req}")

        for info in infos:
            if len(info.filename) > 260:
                errors.append(f"Path exceeds 260-char iiRDS ceiling: {info.filename}")
            if "/" not in info.filename and info.filename != "mimetype":
                errors.append(f"Root-level file forbidden outside META-INF/ or content/: {info.filename}")

        if "META-INF/metadata.rdf" in names:
            try:
                root = ET.fromstring(zf.read("META-INF/metadata.rdf"))
                seen_iris = set()
                for el in root:
                    about = el.attrib.get("{http://www.w3.org/1999/02/22-rdf-syntax-ns#}about")
                    if about:
                        if about in seen_iris:
                            errors.append(f"Duplicate RDF IRI: {about}")
                        seen_iris.add(about)
                if len(seen_iris) < 2:
                    errors.append("metadata.rdf contains fewer than 2 identifiable RDF nodes")
            except ET.ParseError as e:
                errors.append(f"Malformed metadata.rdf XML: {e}")

        if "META-INF/metadata.jsonld" in names:
            try:
                jld = json.loads(zf.read("META-INF/metadata.jsonld").decode("utf-8"))
                if "@context" not in jld or "@graph" not in jld:
                    errors.append("metadata.jsonld missing @context or @graph")
            except Exception as e:
                errors.append(f"Malformed metadata.jsonld: {e}")

        if "META-INF/handover-sha256.json" in names:
            manifest = json.loads(zf.read("META-INF/handover-sha256.json").decode("utf-8"))
            for rel, expected_sha in manifest.get("files", {}).items():
                if rel not in names:
                    errors.append(f"Handover manifest references missing file: {rel}")
                else:
                    actual_sha = hashlib.sha256(zf.read(rel)).hexdigest()
                    if actual_sha != expected_sha:
                        errors.append(f"SHA-256 mismatch on {rel}")
    return errors

if __name__ == "__main__":
    target = sys.argv[1]
    errs = validate_iirds(target)
    if errs:
        print(f"FAIL ({len(errs)} errors) -> {target}")
        for e in errs:
            print(f"  - {e}")
        sys.exit(1)
    size_kb = os.path.getsize(target) / 1024.0
    print(f"PASS [iiRDS 1.3 Validated | {size_kb:.1f} KB] -> {target}")
