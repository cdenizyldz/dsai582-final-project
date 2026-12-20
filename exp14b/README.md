# Side experiment: does a larger model use the tool reports? (exploratory)

Added on 20 Dec 2026, after the main study; not part of the pre-registered analysis and
not used for the paper's main claims. The original code, results and paper are unchanged.

**Question.** With Qwen2.5-7B, 49.5% of the agent's revision replies repeated the
previous reply verbatim after a tool report. Does Qwen2.5-14B-Instruct-AWQ (same
prompts, same tools, same grader) do the same?

**Design, fixed before any 14B output was seen.**
- Conditions: B0 (chain of thought) and P (agent with both checks) only.
- Problems: 64 of the 256 test problems, `subset_ids.txt`, made by `select_subset.py`
  (stratified by subject, proportional quotas, seed 2026705036).
- Main measurement: share of revision replies that repeat the previous reply verbatim;
  also repairs/harms, accuracy with Wilson 95% CIs, P − B0 with a paired bootstrap CI.
  The 7B numbers on the same 64 problems come from the stored runs in `results/test/`.
- Engine settings for a 16 GB T4 (`run_14b.py`): context 10,240 tokens (the longest
  7B agent call needed 10,165), `gpu_memory_utilization` 0.92, fp16. Everything else is
  the unchanged `run_experiment.py` / `physcheck` code.

**Run.** Colab T4: `exp14b/colab_14b.ipynb`, or from the repository root:
`python run_experiment.py prepare && python exp14b/run_14b.py --results results_14b`,
then `python exp14b/summarize.py results_14b`.
Check: replaying the stored 7B replies through `run_14b.py` with a stub model reproduces
the 7B numbers on the subset exactly.
