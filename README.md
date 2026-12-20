# Units and Limits as Tools

DSAI 582 (Agentic AI) final project, Boğaziçi University, Fall 2026. Can Deniz Yıldız (2026705036).

**Question.** Do executable physics sanity checks (a dimension check and a limiting-case check) make a small open LLM agent more reliable on undergraduate physics problems than sampling, self-refinement or generic code verification at matched compute?

## The agent (condition P)

One frozen model (Qwen2.5-7B-Instruct, AWQ 4-bit, served with vLLM) answers in three parts and is then checked by tools that never see the gold answer:

1. **Solve**: a step-by-step solution ending in a boxed number (as in chain of thought).
2. **Plan** (JSON): the given quantities with values and units, the constants used, the target unit, and up to three limiting cases (which symbol goes where, and what the result must become).
3. **Formula** (Python/SymPy): a function `answer(...)` whose parameters are plan symbols and which returns the result as a formula, with no numbers from the problem.

The harness calls `answer()` with SymPy symbols and runs the checks on the symbolic result:

- `dimension_check` (`physcheck/dimensions.py`): sums must be homogeneous, arguments of sin, exp, log and similar functions must be dimensionless, and the result must have the target dimension.
- `limit_check` (`physcheck/limits.py`): SymPy takes each proposed limit of the result and compares it with the expected expression. With the dimension tool on, a limiting case whose expected value has the wrong units is set aside first.
- consistency: the formula, evaluated with the plan's values (converted to SI with pint) and converted to the requested unit, must reproduce the boxed answer within 1 %.

If everything passes, the agent answers. Otherwise all reports go back to the model, which may revise at most twice. A revision replaces the answer only if the tools vouch for it more strongly (`methods._rank`); if nothing passes, the answer is flagged, so an abstaining variant can be scored from the same runs. Model-written code runs in an offline, time-limited Python process (`physcheck/runner.py`); the checks run in a further process (`physcheck/check_cli.py`).

## Conditions

| ID | Condition | Function in `physcheck/methods.py` |
|---|---|---|
| B0 | chain of thought, one call | `chain_of_thought` |
| B1 | self-consistency, k samples, k matched to P's tokens on dev | `self_consistency` |
| B2 | self-refine, two rounds | `self_refine` |
| B3 | program of thoughts, run once | `program_of_thoughts` |
| B4 | B3 + independent re-derivation + comparison | `pot_verify` |
| P | agent with both checks | `agent(use_dim=True, use_lim=True)` |
| P-D / P-L | agent with only the dimension / only the limit check | `agent` |
| P-0 | agent loop with the consistency test but no physics check | `agent(False, False)` |

All conditions share the model, problems, grader and token accounting. The agent variants send the same first prompt; on the test set P-D, P-L and P-0 reuse P's first reply and differ only in which checks trigger a revision.

## Data and grading

UGPhysics (Xu et al., ICML 2025): English problems with a single numerical answer from Classical Mechanics, Theoretical Mechanics, Thermodynamics, Classical Electromagnetism and Electrodynamics whose unit is machine-readable (366 problems). Items labelled numerical whose gold answer is a formula are removed. A stratified random split (seed 2026705036) gives 64 development and 256 test problems. Pre-declared fallback (proposal, Section 3): if B0 scored below 15 % on the development set, the study would switch to the easier levels *Knowledge Recall* and *Laws Application*; B0 scored 31 %, so the full set is used. The grader (`physcheck/grader.py`) accepts an answer within 1 % relative error; `analyze.py` regrades every stored answer with the current grader.

<!-- results:start -->
## Results (test set, 256 problems)

| ID | Condition | Accuracy (%) | 95% CI | Tokens / problem | Seconds / problem |
|---|---|---|---|---|---|
| B0 | chain of thought | 32.0 | 26.2–37.9 | 887 | 1.6 |
| B1 | self-consistency (k = 8) | 36.3 | 30.5–42.2 | 7,089 | 10.3 |
| B2 | self-refine | 31.6 | 26.2–37.5 | 1,846 | 1.8 |
| B3 | program of thoughts | 21.1 | 16.0–26.2 | 527 | 1.4 |
| B4 | program + re-derivation | 28.5 | 23.0–34.4 | 1,895 | 4.5 |
| P-0 | agent, consistency test only | 27.3 | 21.9–32.8 | 5,065 | 11.4 |
| P-D | agent, dimension check only | 27.0 | 21.5–32.8 | 5,897 | 14.0 |
| P-L | agent, limit check only | 27.3 | 21.9–32.8 | 6,602 | 16.4 |
| P | agent, both checks | **27.0** | 21.5–32.4 | 6,727 | 18.8 |

The checked agent did not beat chain of thought (P − B0 = −5.1 points, 95% CI −10.2 to +0.0, Holm-adjusted p = 0.198), and self-consistency at about the same token cost was clearly more accurate (P − B1 = −9.4 points, 95% CI −14.1 to −4.7, Holm-adjusted p = 0.001). The checks carried some information about errors: among the 182 first answers they could judge, a failed dimension check raised the share of wrong answers from 74.2% to 85.5% (lift 1.15, 95% CI 1.06–1.26), a formula that did not reproduce the boxed answer to 86.6% (lift 1.17), and the limit check, whose expectations come from the model, hardly at all (lift 1.06). Revisions did not use that information: of 224 revised problems 1 was repaired and 1 harmed, and 220 of 444 revision replies repeated the previous reply verbatim. Answering only when every check passed gave 40.5% accuracy on 14.5% of the problems. Full tables: `results/test/summary.md`; discussion: `paper/main.pdf`.
<!-- results:end -->

## Run it

`scripts/stage.sh` and vLLM need an NVIDIA GPU (the runs used a Colab T4). On a laptop
without a GPU, install only `pip install -r requirements.txt` and use `pytest`, the
demonstrations below and `python analyze.py --split test --results results`: they work from
the stored replies in `results/`.

```bash
pip install -r requirements.txt vllm   # GPU machine
python -m pytest -q                 # 30 unit and end-to-end tests with a fake model (no GPU needed)
bash scripts/stage.sh setup         # packages, tests, download UGPhysics, make the split
bash scripts/stage.sh smoke         # 12 problems, three conditions
bash scripts/stage.sh dev           # 64 problems, all conditions, fixes k for B1
bash scripts/stage.sh test          # 256 problems, all conditions, analysis
python analyze.py --split test      # tables, statistics and figure from the saved runs
```

### Demonstrations (no GPU needed)

```bash
python scripts/demo.py tools                     # both checks and the grader on an Atwood machine
python scripts/demo.py replay --file results/test/P.jsonl --id Electrodynamics-465
                                                 # re-run the tools on stored agent replies, attempt by attempt
python scripts/demo.py agent --split dev --n 1   # live agent on one problem (GPU + vLLM)
```

Runs are resumable: results are appended in chunks and finished problems are skipped. On Colab, open `notebooks/final_colab.ipynb`: the launcher cell starts `scripts/next.sh` in the background, which works through the commands in `scripts/queue.txt`; results go to Google Drive when it is mounted.

## Reproducing the paper's numbers

The test results in the paper come from the code at commit `276146f` (`git checkout 276146f`);
later commits only add analysis, the paper and opt-in fixes that are off by default. Everything after the
model calls runs on a laptop from the stored records in `results/`:

```bash
python analyze.py --split test --results results    # results/test/summary.md, stats.json, tables.tex, figure
python analyze.py --split dev --results results
python scripts/reeval.py --results results --split test --method P   # tools again on stored replies, with and without the fixes below
python scripts/determinism.py results/dev/B0.jsonl results/lab1/dev/B0.jsonl results/determinism.json
python scripts/labels.py score results <sheets folder>    # hand labels; writes results/labels_summary.json
python scripts/fill_paper.py results                       # paper/numbers.tex and paper/generated/
cd paper && latexmk -pdf main.tex
```

`results/<split>_items.jsonl` keeps each problem's id, subject, level, unit and gold answer;
the problem texts are not in the repository (they are in UGPhysics, under the same ids).
The filled labelling sheets show the problem texts, so they stay out of the repository too;
the hand labels themselves (error type per problem, the grader-audit verdicts) are kept in
`results/labels_summary.json`.

## Known issues

Two harness bugs were found after the test run. Both are fixed in the code but **off by
default**, so that the stored results are reproduced exactly; `PHYSCHECK_FIXES=1` turns the
fixes on (`scripts/reeval.py` measures their effect, see the paper's Section V):

* **Indented code.** When the model put its ```` ```python ```` block under a numbered list
  item, every line was indented and Python refused the program (`IndentationError`), so the
  checks could not run on that attempt. Fix: `textwrap.dedent` (`methods.code_block`).
* **Some LaTeX units were misread.** `\mathrm{m/s}^{2}` was read as (m/s)², `\mu\mathrm{C}`
  as atomic mass unit × coulomb, `\mathrm{k}\Omega` with k as Boltzmann's constant, and
  `J/kg°C` not at all; cleaning a compound unit with °C twice gave `delta_delta_degC`.
  Fix: `units._fix_latex_unit` and an idempotent °C rule.

Greedy decoding on a batched GPU is not bitwise reproducible: two B0 runs on the development
set gave identical text on 52 of 64 problems (same grade on all 64). A rerun of a condition
can therefore differ in a few answers.

## Layout

```
physcheck/   units.py dimensions.py limits.py runner.py check_cli.py   tools
             grader.py data.py llm.py prompts.py methods.py           experiment
run_experiment.py   run conditions on a split, resumable
analyze.py          accuracy, paired tests, detector statistics, LaTeX tables
scripts/            Colab job (stage.sh, next.sh, queue.txt), demo.py (oral exam),
                    reeval.py, determinism.py, labels.py, export_items.py, fill_paper.py
results/            stored runs: dev/ and test/ (one jsonl per condition), lab1/ (a B0 rerun),
                    problem metadata without text, hand labels
paper/              IEEE-style paper (LaTeX)
tests/              30 tests
```
