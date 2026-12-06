#!/usr/bin/env python3
"""
Webcognita LLC — Unified iiRDS 1.3 REST API & Model Context Protocol (MCP) Server
Supports:
  1. HTTP REST API + HTTP JSON-RPC MCP (`python3 scripts/iirds_rest_mcp_server.py --port 8771`)
  2. Standard MCP stdio transport (`python3 scripts/iirds_rest_mcp_server.py --stdio`)
"""
import argparse, hashlib, json, os, sys, zipfile
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IIRDS_FILES = [f for f in os.listdir(os.path.join(REPO_ROOT, "build")) if f.endswith(".iirds")]
IIRDS_PATH = os.path.join(REPO_ROOT, "build", IIRDS_FILES[0])

def load_package():
    with zipfile.ZipFile(IIRDS_PATH, "r") as zf:
        names = zf.namelist()
        rdf = zf.read("META-INF/metadata.rdf").decode("utf-8", errors="replace") if "META-INF/metadata.rdf" in names else ""
        jld = json.loads(zf.read("META-INF/metadata.jsonld").decode("utf-8")) if "META-INF/metadata.jsonld" in names else {}
        handover = json.loads(zf.read("META-INF/handover-sha256.json").decode("utf-8")) if "META-INF/handover-sha256.json" in names else {}
        topics = [n for n in jld.get("@graph", []) if n.get("@type") == "iirds:Topic"]
    sha = hashlib.sha256(open(IIRDS_PATH, "rb").read()).hexdigest()
    return {"path": os.path.basename(IIRDS_PATH), "sha256": sha, "rdf": rdf, "jsonld": jld, "handover": handover, "topics": topics}

PKG = load_package()

def search_topics(q="", role="", limit=5):
    ql, rl = q.lower().strip(), role.upper().strip()
    hits = []
    for t in PKG["topics"]:
        title = str(t.get("iirds:title") or t.get("skos:prefLabel", {}).get("@value", ""))
        roles = [str(r).split("_")[-1].upper() for r in t.get("wc:applicableCertificateRole", t.get("wc:applicableEmergencyRole", []))]
        if rl and rl not in roles:
            continue
        if not ql or ql in title.lower() or ql in json.dumps(t).lower():
            hits.append({"id": t.get("@id"), "title": title, "roles": roles, "node": t})
    return hits[:limit]

def handle_mcp_rpc(req):
    mid = req.get("id")
    method = req.get("method", "")
    params = req.get("params") or {}
    if method == "initialize":
        return {"jsonrpc": "2.0", "id": mid, "result": {"protocolVersion": "2024-11-05", "serverInfo": {"name": f"webcognita-iirds-{PKG['path']}", "version": "1.3.0"}, "capabilities": {"tools": {}}}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": mid, "result": {"tools": [
            {"name": "query_iirds_topics", "description": "Search validated iiRDS 1.3 regulatory/operational topic nodes by keyword and role facet.", "inputSchema": {"type": "object", "properties": {"query": {"type": "string"}, "role": {"type": "string"}, "limit": {"type": "integer"}}}},
            {"name": "verify_iirds_handover", "description": "Verify iiRDS 1.3 container SHA-256 chain-of-custody manifest.", "inputSchema": {"type": "object", "properties": {}}}
        ]}}
    if method == "tools/call":
        tname = params.get("name")
        args = params.get("arguments") or {}
        if tname == "query_iirds_topics":
            res = search_topics(args.get("query", ""), args.get("role", ""), int(args.get("limit", 5)))
            return {"jsonrpc": "2.0", "id": mid, "result": {"content": [{"type": "text", "text": json.dumps(res, indent=2)}]}}
        if tname == "verify_iirds_handover":
            return {"jsonrpc": "2.0", "id": mid, "result": {"content": [{"type": "text", "text": json.dumps({"archive": PKG["path"], "archive_sha256": PKG["sha256"], "topic_count": len(PKG["topics"]), "handover": PKG["handover"]}, indent=2)}]}}
    return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"Method not found: {method}"}}

class Handler(BaseHTTPRequestHandler):
    def _send(self, code, payload, ctype="application/json"):
        body = payload.encode("utf-8") if isinstance(payload, str) else json.dumps(payload, indent=2).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        u = urlparse(self.path)
        qs = parse_qs(u.query)
        if u.path == "/api/iirds/manifest":
            self._send(200, {"standard": "iiRDS 1.3", "archive": PKG["path"], "sha256": PKG["sha256"], "total_topics": len(PKG["topics"]), "handover": PKG["handover"]})
        elif u.path == "/api/iirds/metadata.jsonld":
            self._send(200, PKG["jsonld"], "application/ld+json")
        elif u.path == "/api/iirds/metadata.rdf":
            self._send(200, PKG["rdf"], "application/rdf+xml")
        elif u.path == "/api/iirds/topics":
            q = qs.get("q", [""])[0]
            role = qs.get("role", [""])[0]
            limit = int(qs.get("limit", ["5"])[0])
            self._send(200, {"archive": PKG["path"], "count": len(PKG["topics"]), "results": search_topics(q, role, limit)})
        else:
            self._send(200, {"service": "Webcognita iiRDS 1.3 REST + MCP Server", "endpoints": ["/api/iirds/manifest", "/api/iirds/topics?q=&role=", "/api/iirds/metadata.jsonld", "/api/iirds/metadata.rdf", "POST /mcp"]})

    def do_POST(self):
        if urlparse(self.path).path == "/mcp":
            length = int(self.headers.get("Content-Length", 0))
            req = json.loads(self.rfile.read(length).decode("utf-8"))
            self._send(200, handle_mcp_rpc(req))
        else:
            self._send(404, {"error": "Not found"})

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8771)
    ap.add_argument("--stdio", action="store_true")
    args = ap.parse_args()
    if args.stdio:
        for line in sys.stdin:
            line = line.strip()
            if line:
                sys.stdout.write(json.dumps(handle_mcp_rpc(json.loads(line))) + "\n")
                sys.stdout.flush()
    else:
        print(f"Serving {PKG['path']} ({len(PKG['topics'])} iiRDS 1.3 topics) on http://127.0.0.1:{args.port}")
        HTTPServer(("127.0.0.1", args.port), Handler).serve_forever()
