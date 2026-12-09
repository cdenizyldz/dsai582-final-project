"""The frozen language model behind every condition.

All conditions call `LLM.chat(conversations, n, temperature, max_tokens)` and
get back token counts, so compute can be compared fairly.
Backends: "vllm" (fast, used on Colab) and "hf" (plain transformers, slower
fallback). `ScriptedLLM` returns canned replies for the unit tests.
"""
from __future__ import annotations

from dataclasses import dataclass

DEFAULT_MODEL = "Qwen/Qwen2.5-7B-Instruct-AWQ"


@dataclass
class Generation:
    text: str
    prompt_tokens: int
    completion_tokens: int


class LLM:
    def __init__(self, model: str = DEFAULT_MODEL, backend: str = "vllm",
                 max_model_len: int = 16384, seed: int = 0, hf_batch_size: int = 8):
        self.model_name, self.backend, self.seed = model, backend, seed
        self.max_model_len = max_model_len
        self.hf_batch_size = hf_batch_size
        if backend == "vllm":
            from vllm import LLM as VLLM
            self.engine = VLLM(model=model, max_model_len=max_model_len, seed=seed,
                               gpu_memory_utilization=0.90)
        elif backend == "hf":
            import torch
            from transformers import AutoModelForCausalLM, AutoTokenizer
            self.tok = AutoTokenizer.from_pretrained(model, padding_side="left")
            self.model = AutoModelForCausalLM.from_pretrained(
                model, torch_dtype=torch.float16, device_map="auto").eval()
        else:
            raise ValueError(backend)

    def chat(self, conversations: list[list[dict]], n: int = 1, temperature: float = 0.0,
             max_tokens: int = 1536) -> list[list[Generation]]:
        if not conversations:
            return []
        if self.backend == "vllm":
            return self._chat_vllm(conversations, n, temperature, max_tokens)
        return self._chat_hf(conversations, n, temperature, max_tokens)

    def _chat_vllm(self, conversations, n, temperature, max_tokens):
        from vllm import SamplingParams
        params = SamplingParams(n=n, temperature=temperature, max_tokens=max_tokens,
                                top_p=0.95 if temperature > 0 else 1.0)
        # A conversation that no longer fits in the context window gets an empty
        # reply (the method then treats it as "no answer") instead of crashing the run.
        tok = self.engine.get_tokenizer()
        lengths = [len(tok.apply_chat_template(c, add_generation_prompt=True, tokenize=True))
                   for c in conversations]
        fits = [i for i, L in enumerate(lengths) if L + max_tokens <= self.max_model_len]
        outs = self.engine.chat([conversations[i] for i in fits], params, use_tqdm=False)
        result = [[Generation("", L, 0)] * n for L in lengths]
        for i, out in zip(fits, outs):
            p = len(out.prompt_token_ids)
            result[i] = [Generation(o.text, p, len(o.token_ids)) for o in out.outputs]
        if len(fits) < len(conversations):
            print(f"[fp] {len(conversations) - len(fits)} conversation(s) too long, skipped",
                  flush=True)
        return result

    def _chat_hf(self, conversations, n, temperature, max_tokens):
        import torch
        result = []
        for start in range(0, len(conversations), self.hf_batch_size):
            chunk = conversations[start:start + self.hf_batch_size]
            texts = [self.tok.apply_chat_template(c, add_generation_prompt=True, tokenize=False)
                     for c in chunk]
            enc = self.tok(texts, return_tensors="pt", padding=True).to(self.model.device)
            with torch.no_grad():
                gen = self.model.generate(
                    **enc, max_new_tokens=max_tokens, do_sample=temperature > 0,
                    temperature=temperature if temperature > 0 else None,
                    top_p=0.95 if temperature > 0 else None, num_return_sequences=n,
                    pad_token_id=self.tok.eos_token_id)
            width = enc["input_ids"].shape[1]
            for i in range(len(chunk)):
                p = int(enc["attention_mask"][i].sum())
                gens = []
                for j in range(n):
                    ids = gen[i * n + j][width:]
                    ids = ids[ids != self.tok.pad_token_id]
                    gens.append(Generation(self.tok.decode(ids, skip_special_tokens=True),
                                           p, len(ids)))
                result.append(gens)
        return result


class ScriptedLLM:
    """Test double: replies come from a function of the last user message."""
    model_name = "scripted"

    def __init__(self, reply_fn):
        self.reply_fn = reply_fn
        self.calls = 0

    def chat(self, conversations, n=1, temperature=0.0, max_tokens=1536):
        self.calls += len(conversations)
        return [[Generation(self.reply_fn(conv, j), 100, 50) for j in range(n)]
                for conv in conversations]
