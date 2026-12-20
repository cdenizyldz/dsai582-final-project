"""Fixed 64-problem subset of the 256 test problems for the 14B side experiment.

Rule (stated before any 14B output was seen): stratified by subject, each subject's
quota proportional to its share of the 256 test problems (largest remainder), problems
drawn with random.Random(2026705036) from the subject's ids sorted alphabetically.
Writes exp14b/subset_ids.txt. Re-running gives the same list.
"""
import json
import os
import random
from collections import defaultdict

SEED, N = 2026705036, 64
here = os.path.dirname(os.path.abspath(__file__))
items = [json.loads(l) for l in open(os.path.join(here, "..", "results", "test_items.jsonl"))]
by_subject = defaultdict(list)
for it in items:
    by_subject[it["subject"]].append(it["id"])
exact = {s: N * len(v) / len(items) for s, v in by_subject.items()}
quota = {s: int(x) for s, x in exact.items()}
for s in sorted(exact, key=lambda s: (-(exact[s] - quota[s]), s))[:N - sum(quota.values())]:
    quota[s] += 1
rng = random.Random(SEED)
chosen = []
for s in sorted(by_subject):
    chosen += rng.sample(sorted(by_subject[s]), quota[s])
with open(os.path.join(here, "subset_ids.txt"), "w") as f:
    f.write("\n".join(chosen) + "\n")
print({s: quota[s] for s in sorted(quota)}, len(chosen))
