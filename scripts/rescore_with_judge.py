#!/usr/bin/env python3
"""Re-score saved tau2 results with the gating judge. Does not re-simulate.

Reads a tau2 Results JSON file, or a directory that contains results.json.
Uses assistant message text only. Requires ANTHROPIC_API_KEY unless
EX_COMMUNICATE_SCORER=matcher.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ex_bench.communicate import communicate_metrics  # noqa: E402
from ex_bench.judge import judge_metadata, judge_task, scorer_mode  # noqa: E402


def _load(path: Path) -> dict:
    if path.is_dir():
        path = path / "results.json"
    return json.loads(path.read_text(encoding="utf-8"))


def _assistant_messages(simulation: dict) -> list[str]:
    spoken = []
    for message in simulation.get("messages") or []:
        if message.get("role") == "assistant" and isinstance(message.get("content"), str):
            text = message["content"].strip()
            if text:
                spoken.append(text)
    return spoken


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("results", type=Path)
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()
    mode = scorer_mode()
    if mode == "judge" and not os.getenv("ANTHROPIC_API_KEY"):
        print("ANTHROPIC_API_KEY is not set")
        return 2
    payload = _load(args.results)
    rows = []
    for simulation in payload.get("simulations") or []:
        task_id = simulation["task_id"]
        termination = simulation.get("termination_reason")
        if isinstance(termination, dict):
            termination = termination.get("value")
        stopped = termination in {"agent_stop", "user_stop"}
        reward_info = simulation.get("reward_info") or {}
        db_check = reward_info.get("db_check")
        db_check_missing = not isinstance(db_check, dict)
        db_match = False if db_check_missing else bool(db_check.get("db_match"))
        spoken = _assistant_messages(simulation)
        matcher_pass = None
        judge_pass = None
        judged = {}
        if stopped:
            matcher = communicate_metrics(task_id, spoken)
            matcher_pass = bool(matcher["communicate_met_gating"])
            if mode == "judge":
                judged = judge_task(task_id, spoken)
                judge_pass = bool(judged["judge_pass"])
        gating = matcher_pass if mode == "matcher" else bool(judge_pass)
        rows.append(
            {
                "task_id": task_id,
                "trial": simulation.get("trial"),
                "termination_reason": termination,
                "db_match": db_match,
                "db_check_missing": db_check_missing,
                "matcher_pass": matcher_pass,
                "judge_pass": judge_pass,
                "agreement": None if judge_pass is None or matcher_pass is None else matcher_pass == judge_pass,
                "reward": 1.0 if stopped and db_match and gating else 0.0,
                "judge_skipped": not stopped,
                "judge_usage": judged.get("judge_usage"),
            }
        )
    report = {"runs": rows, **judge_metadata()}
    text = json.dumps(report, indent=2) + "\n"
    if args.out:
        args.out.write_text(text, encoding="utf-8")
    else:
        print(text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
