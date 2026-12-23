"""Command-line entry point for EX Bench."""

from __future__ import annotations

import argparse
import json
import sys

from ex_bench.tau2_setup import ensure_tau2_data_dir

ensure_tau2_data_dir()

from ex_bench.register import register_ex_domain  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="ex-bench")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("register", help="Register the EX domain with tau2 and print registry info.")
    spike = sub.add_parser("spike", help="Run the tau2 registration spike.")
    spike.add_argument("--json", action="store_true")

    args = parser.parse_args(argv)
    register_ex_domain()

    if args.command == "register":
        from tau2.registry import registry

        print(json.dumps(registry.get_info().model_dump(), indent=2))
        return 0

    if args.command == "spike":
        from ex_bench.spike import run_spike

        result = run_spike()
        if args.json:
            print(json.dumps(result, indent=2))
        else:
            print(result["summary"])
        return 0 if result["ok"] else 1

    return 1


if __name__ == "__main__":
    sys.exit(main())
