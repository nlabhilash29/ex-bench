#!/usr/bin/env python3
"""Score the gating judge against data/ex/judge_validation.json.

Live judging needs ANTHROPIC_API_KEY. --check only validates the file.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ex_bench.communicate import load_communicate_requirements  # noqa: E402
from ex_bench.judge import JUDGE_MODEL, judge_metadata, judge_requirement  # noqa: E402

PRICES = {
    "claude-sonnet-5-6": (2.0, 10.0, 2.5, 0.10),
    "claude-haiku-5-5": (0.10, 0.50, 0.125, 0.01),
    "claude-opus-5-6": (4.0, 20.0, 5.0, 0.20),
}


def _requirement(task_id: str, kind: str) -> dict:
    for item in load_communicate_requirements()[task_id]:
        if item["kind"] == kind:
            return item
    raise SystemExit(f"No {kind} requirement for {task_id}")


def _cost(usage: dict) -> float:
    inp, out, write, read = PRICES[JUDGE_MODEL]
    prompt = usage["prompt_tokens"]
    completion = usage["completion_tokens"]
    cache_write = usage["cache_write_tokens"]
    cache_read = usage["cache_read_tokens"]
    uncached = max(prompt - cache_write - cache_read, 0)
    return (
        uncached * inp + completion * out + cache_write * write + cache_read * read
    ) / 1_000_000


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="Validate the file and exit")
    args = parser.parse_args()
    payload = json.loads((ROOT / "data" / "ex" / "judge_validation.json").read_text(encoding="utf-8"))
    cases = payload["cases"]
    if args.check:
        print(f"validation cases: {len(cases)}")
        return 0
    if not os.getenv("ANTHROPIC_API_KEY"):
        print("ANTHROPIC_API_KEY is not set; live judge validation was not run")
        return 2

    false_pos = []
    false_neg = []
    correct = 0
    usage = {
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "cache_write_tokens": 0,
        "cache_read_tokens": 0,
    }
    for case in cases:
        requirement = _requirement(case["task_id"], case["kind"])
        verdict = judge_requirement(
            requirement["requirement_id"],
            case["kind"],
            requirement["key_point"],
            case["messages"],
        )
        for field in usage:
            usage[field] += verdict["usage"][field]
        predicted = bool(verdict["conveyed"])
        if predicted == case["expected"]:
            correct += 1
        elif predicted and not case["expected"]:
            false_pos.append(case["id"])
        else:
            false_neg.append(case["id"])
    print(
        json.dumps(
            {
                "cases": len(cases),
                "accuracy": correct / len(cases),
                "false_positives": false_pos,
                "false_negatives": false_neg,
                "cost_usd": _cost(usage),
                "usage": usage,
                **judge_metadata(),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
