"""Pre-declared rule (proposal, Section 3): if B0 scores below 15 % on the
development set, switch to the easier slice. Exit code 0 = keep the full set."""
import json
import sys

path = sys.argv[1]
recs = [json.loads(l) for l in open(path) if l.strip()]
acc = sum(r["correct"] for r in recs) / len(recs)
print(f"[fp] B0 development accuracy {acc:.3f} on {len(recs)} problems "
      f"({'keep the full set' if acc >= 0.15 else 'BELOW 15%: use the easier slice'})")
sys.exit(0 if acc >= 0.15 else 3)
