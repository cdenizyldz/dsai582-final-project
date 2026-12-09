# Units and Limits as Tools

DSAI 582 (Agentic AI) final project, Boğaziçi University, Fall 2026. Can Deniz Yıldız (2026705036).

**Question.** Do executable physics sanity checks (a dimension check and a limiting-case check) make a small open LLM agent more reliable on undergraduate physics problems than sampling, self-refinement or generic code verification at matched compute?

## The agent (condition P)

One frozen model (Qwen2.5-7B-Instruct, AWQ 4-bit, served with vLLM) runs a plan, solve, check, revise loop:

1. **Plan** (JSON): knowns with values and units, constants, target unit, principles, up to three limiting cases.
2. **Solve** (Python/SymPy): derive the result symbolically as `answer_expr`, with no numbers.
3. **Check** with tools that never see the gold answer:
   - `dimension_check` (`physcheck/dimensions.py`): sums must be homogeneous, arguments of sin, exp, log and similar functions must be dimensionless, and the result must have the target dimension.
   - `limit_check` (`physcheck/limits.py`): SymPy takes each proposed limit of the result and compares it with the expected expression.
   - The offline, time-limited Python runner (`physcheck/runner.py`) is shared with the code baselines.
4. **Answer** if the checks pass. Otherwise the agent revises from the tool reports, at most twice, and then answers with a flag.

The harness substitutes the plan's values (converted to SI with pint) into `answer_expr` and converts the result to the requested unit.

## Conditions

| ID | Condition | File / function |
|---|---|---|
| B0 | chain of thought, one call | `methods.chain_of_thought` |
| B1 | self-consistency, k samples, k matched to P's tokens | `methods.self_consistency` |
| B2 | self-refine, two rounds | `methods.self_refine` |
| B3 | program of thoughts, run once | `methods.program_of_thoughts` |
| B4 | B3 + independent re-derivation + comparison | `methods.pot_verify` |
| P / P-D / P-L | agent with both checks / dimension only / limits only | `methods.agent` |

All conditions share the model, problems, grader and token accounting.

## Data and grading

UGPhysics (Xu et al., ICML 2025): English, single numerical answer, from Classical Mechanics, Theoretical Mechanics, Thermodynamics, Classical Electromagnetism and Electrodynamics. Items labelled numerical whose gold answer is actually a formula are removed. A stratified random split (seed 2026705036) gives 64 development and 256 test problems. Pre-declared fallback (proposal, Section 3): if B0 scores below 15 % on the development set, the study switches to the easier slice of UGPhysics levels *Knowledge Recall* and *Laws Application* (`prepare --slice easy`). The grader (`physcheck/grader.py`) accepts an answer within 1 % relative error.

## Run it

```bash
pip install -r requirements.txt vllm
python -m pytest -q                 # unit + end-to-end tests with a fake model (no GPU needed)
bash scripts/stage.sh setup         # packages, tests, download UGPhysics, make the split
bash scripts/stage.sh smoke         # 8 problems, three conditions
bash scripts/stage.sh dev           # 64 problems, all conditions, fixes k for B1
bash scripts/stage.sh test          # 256 problems, all conditions, analysis
```

Runs are resumable: results are appended in chunks and finished problems are skipped.
On Colab, open `notebooks/final_colab.ipynb`; its launcher cell runs `scripts/next.sh` in the background and follows the log.

## Layout

```
physcheck/   units.py  dimensions.py  limits.py  runner.py   tools
             grader.py data.py llm.py prompts.py methods.py   experiment
             check_cli.py                                      checks in a separate process
run_experiment.py  analyze.py  scripts/  notebooks/  tests/
```
