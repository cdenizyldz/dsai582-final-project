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

## Run it

```bash
pip install -r requirements.txt vllm
python -m pytest -q                 # unit and end-to-end tests with a fake model (no GPU needed)
bash scripts/stage.sh setup         # packages, tests, download UGPhysics, make the split
bash scripts/stage.sh smoke         # 12 problems, three conditions
bash scripts/stage.sh dev           # 64 problems, all conditions, fixes k for B1
bash scripts/stage.sh test          # 256 problems, all conditions, analysis
python analyze.py --split test      # tables, statistics and figure from the saved runs
```

### Demonstrations (no GPU needed)

```bash
python scripts/demo.py tools                     # both checks and the grader on an Atwood machine
python scripts/demo.py replay --file results/test/P.jsonl --id <problem id>
                                                 # re-run the tools on stored agent replies, attempt by attempt
python scripts/demo.py agent --split dev --n 1   # live agent on one problem (GPU + vLLM)
```

Runs are resumable: results are appended in chunks and finished problems are skipped. On Colab, open `notebooks/final_colab.ipynb`: the launcher cell starts `scripts/next.sh` in the background, which works through the commands in `scripts/queue.txt`; results go to Google Drive when it is mounted.

## Layout

```
physcheck/   units.py dimensions.py limits.py runner.py check_cli.py   tools
             grader.py data.py llm.py prompts.py methods.py           experiment
run_experiment.py   run conditions on a split, resumable
analyze.py          accuracy, paired tests, detector statistics, LaTeX tables
scripts/            Colab job (stage.sh, next.sh, queue.txt), peek.py, fill_paper.py
paper/              IEEE-style paper (LaTeX)
tests/              28 tests
```
