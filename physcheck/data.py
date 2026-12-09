"""UGPhysics loading and the fixed dev/test split.

Data: https://huggingface.co/datasets/UGPhysics/ugphysics (one folder per
subject with en.jsonl / zh.jsonl). We keep English problems with ONE answer
of the allowed types from mechanics, thermodynamics and electromagnetism,
then draw a stratified (by subject) random sample with a fixed seed.
"""
from __future__ import annotations

import json
import os
import random
from collections import defaultdict

from .grader import last_boxed, parse_number
from .units import clean_unit

SUBJECTS = ["ClassicalMechanics", "TheoreticalMechanics", "Thermodynamics",
            "ClassicalElectromagnetism", "Electrodynamics"]
SEED = 2026705036


def download(target_dir: str = "data/ugphysics") -> str:
    """Download the dataset from Hugging Face (run this on Colab)."""
    from huggingface_hub import snapshot_download
    snapshot_download(repo_id="UGPhysics/ugphysics", repo_type="dataset", local_dir=target_dir)
    return target_dir


def _read_jsonl(path: str) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


# Pre-declared fallback (proposal, Section 3): if B0 scores below 15 % on the
# development items, the study uses this easier slice of UGPhysics instead.
EASY_LEVELS = ("Knowledge Recall", "Laws Application")


def load_pool(data_dir: str, answer_types=("NV",), subjects=SUBJECTS, levels=None) -> list[dict]:
    """All eligible problems, each normalised to a small dict.

    Eligible: English, one answer of an allowed type, and for numerical answers a
    gold answer that really is a number (some items labelled NV hold a formula).
    """
    pool = []
    for subject in subjects:
        path = os.path.join(data_dir, subject, "en.jsonl")
        for i, raw in enumerate(_read_jsonl(path)):
            if str(raw.get("is_multiple_answer", False)).strip().lower() in ("true", "1"):
                continue
            atype = raw.get("answer_type", "")
            if isinstance(atype, list):
                if len(atype) != 1:
                    continue
                atype = atype[0]
            atype = str(atype).strip().strip("[]'\" ")
            if atype not in answer_types:
                continue
            answers = raw.get("answers")
            if isinstance(answers, list):
                if len(answers) != 1:
                    continue
                answers = answers[0]
            if "NV" in answer_types and atype == "NV" and parse_number(
                    last_boxed(str(answers)) or str(answers), allow_unit=False) is None:
                continue  # labelled numerical, but the gold answer is a formula
            unit = raw.get("unit") or ""
            if isinstance(unit, list):
                unit = unit[0] if len(unit) == 1 else ""
            if not clean_unit(str(unit)):  # "None", "\\text{None}", "" -> no unit given
                unit = ""
            level = str(raw.get("level") or "")
            if levels and level not in levels:
                continue
            pool.append({
                "id": f"{subject}-{raw.get('index', i)}",
                "subject": subject,
                "problem": raw["problem"],
                "answer": str(answers),
                "answer_type": atype,
                "unit": str(unit),
                "level": level,
                "solution": raw.get("solution", ""),
            })
    return pool


def split(pool: list[dict], n_dev: int = 64, n_test: int = 256, seed: int = SEED):
    """Stratified by subject: each subject contributes in proportion to its size."""
    rng = random.Random(seed)
    by_subject = defaultdict(list)
    for p in pool:
        by_subject[p["subject"]].append(p)
    for items in by_subject.values():
        rng.shuffle(items)
    total = len(pool)
    dev, test = [], []
    for subject, items in sorted(by_subject.items()):
        share = len(items) / total
        k_dev, k_test = round(n_dev * share), round(n_test * share)
        dev += items[:k_dev]
        test += items[k_dev:k_dev + k_test]
    rng.shuffle(dev)
    rng.shuffle(test)
    return dev[:n_dev], test[:n_test]


def save_split(dev, test, out_dir: str = "data") -> None:
    os.makedirs(out_dir, exist_ok=True)
    for name, items in (("dev", dev), ("test", test)):
        with open(os.path.join(out_dir, f"{name}.jsonl"), "w", encoding="utf-8") as f:
            for it in items:
                f.write(json.dumps(it, ensure_ascii=False) + "\n")


def load_split(name: str, data_dir: str = "data") -> list[dict]:
    return _read_jsonl(os.path.join(data_dir, f"{name}.jsonl"))
