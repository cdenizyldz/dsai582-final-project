"""Side experiment: B0 and P with Qwen2.5-14B-Instruct-AWQ on the fixed 64-problem subset.

The original code is used unchanged; this wrapper only
  * builds the vLLM engine with settings that fit a 14B AWQ model on a 16 GB T4
    (context window, memory share, optional eager mode), and
  * restricts the test split to exp14b/subset_ids.txt.
Usage (from the repository root, after `python run_experiment.py prepare`):
  python exp14b/run_14b.py --results <dir> [--methods B0,P]
Environment: MAXLEN (default 10240: the longest 7B agent call needed 10165 tokens),
GPU_UTIL (default 0.92), EAGER=1 to skip CUDA graphs (saves memory, slower).
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)

import physcheck.data as data          # noqa: E402
import physcheck.llm as llm_mod        # noqa: E402
import run_experiment                  # noqa: E402

MODEL = os.environ.get("MODEL14", "Qwen/Qwen2.5-14B-Instruct-AWQ")
MAXLEN = int(os.environ.get("MAXLEN", "10240"))
GPU_UTIL = float(os.environ.get("GPU_UTIL", "0.92"))
EAGER = os.environ.get("EAGER", "0") == "1"


class LLM14(llm_mod.LLM):
    def __init__(self, model=MODEL, backend="vllm", max_model_len=MAXLEN, seed=0, **_):
        if backend != "vllm":
            super().__init__(model, backend, max_model_len, seed)
            return
        from vllm import LLM as VLLM
        self.model_name, self.backend, self.seed = model, backend, seed
        self.max_model_len, self.hf_batch_size = MAXLEN, 8
        self.engine = VLLM(model=model, max_model_len=MAXLEN, seed=seed,
                           gpu_memory_utilization=GPU_UTIL, enforce_eager=EAGER,
                           dtype="float16")
        print(f"[14b] engine up: max_model_len={MAXLEN} gpu_util={GPU_UTIL} eager={EAGER}",
              flush=True)


ids = [l.strip() for l in open(os.path.join(ROOT, "exp14b", "subset_ids.txt")) if l.strip()]
_orig_load = data.load_split


def load_subset(name, data_dir="data"):
    items = {it["id"]: it for it in _orig_load(name, data_dir)}
    missing = [i for i in ids if i not in items]
    if missing:
        raise SystemExit(f"[14b] {len(missing)} subset ids not in data/{name}.jsonl: {missing[:3]}")
    return [items[i] for i in ids]


llm_mod.LLM = LLM14
data.load_split = load_subset

if __name__ == "__main__":
    args = sys.argv[1:]
    if "--methods" not in args:
        args += ["--methods", "B0,P"]
    sys.argv = ["run_experiment.py", "run", "--split", "test", "--model", MODEL,
                "--chunk", "16"] + args
    run_experiment.main()
