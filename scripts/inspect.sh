#!/bin/bash
# Ad-hoc inspection commands (edited as needed during development).
echo "[fp] inspect $(date +%H:%M:%S)"
python - <<'PY'
import json, collections
rows = [json.loads(l) for l in open("data/ugphysics/ClassicalMechanics/en.jsonl")]
print("KEYS", sorted(rows[0].keys()))
for k in rows[0]:
    if k not in ("problem", "solution", "answers"):
        c = collections.Counter(str(r.get(k))[:40] for r in rows)
        print("FIELD", k, len(c), c.most_common(6))
PY
for f in /content/smoke/dev/P.jsonl; do [ -f "$f" ] && python scripts/peek.py "$f" | cut -c1-240; done
