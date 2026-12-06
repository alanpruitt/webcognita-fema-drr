#!/usr/bin/env python3
"""
Webcognita LLC — FEMA Disaster Response Registry (DRR) Readiness Scenario Generator
Generates balanced Pattern / Rule / Solve multiple-choice drills across DRR-ADMIN,
EOC-OPS, PA-GRANT, and USAR-FIELD grounded strictly in pwa/drr_corpus.json.
"""
import os, json, random, urllib.request

BASE = os.path.expanduser("~/webcognita-fema-drr")
CORPUS = json.load(open(os.path.join(BASE, "pwa", "drr_corpus.json"), encoding="utf-8"))["records"]
OUT = os.path.join(BASE, "pwa", "drill_bank.json")
bank = json.load(open(OUT, encoding="utf-8")) if os.path.exists(OUT) else []
seen = {q["cite"] for q in bank}

TARGET_ROLES = ["DRR-ADMIN", "EOC-OPS", "PA-GRANT", "USAR-FIELD"]
PER_ROLE = 3

for role in TARGET_ROLES:
    candidates = [r for r in CORPUS if role in r.get("roles", []) and len(r.get("text", "")) > 240 and r["citation"] not in seen]
    random.seed(f"drr-{role}")
    random.shuffle(candidates)
    added = 0
    for rec in candidates:
        if added >= PER_ROLE:
            break
        prompt = f"""Create 1 FEMA Disaster Response Registry (DRR) readiness scenario for role {role} grounded ONLY in the authoritative SSoT excerpt below.
Return valid JSON ONLY with keys: "role", "cite", "query", "stem", "choices" (array of 3 strings prefixed "A. ", "B. ", "C. "), "ans" (integer 0, 1, or 2), and "prs" (string with "Pattern: ...", "Rule: ...", "Solve: ...").

### SSoT EXCERPT ({rec['citation']}) ###
{rec['text'][:1500]}
###"""
        body = json.dumps({"model": "gemma2:2b", "prompt": prompt, "format": "json", "stream": False}).encode()
        req = urllib.request.Request("http://localhost:11434/api/generate", data=body, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=180) as resp:
                q = json.loads(json.loads(resp.read().decode())["response"])
            if isinstance(q.get("choices"), list) and len(q["choices"]) == 3 and q.get("ans") in (0, 1, 2) and q.get("stem") and q.get("prs"):
                q["role"] = role
                q["cite"] = rec["citation"]
                q["query"] = rec["citation"].replace("44 CFR ", "").split("—")[0].strip()
                bank.append(q)
                seen.add(rec["citation"])
                added += 1
                json.dump(bank, open(OUT, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
                print(f"[{role} {added}/{PER_ROLE}] {q['cite']}")
        except Exception as e:
            print(f"Skip {rec['citation']}: {e}")

print(f"Total DRR Readiness scenarios in pwa/drill_bank.json: {len(bank)}")
