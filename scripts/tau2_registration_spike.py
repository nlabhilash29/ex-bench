#!/usr/bin/env python3
"""Run the M0 tau2 registration spike and print the outcome."""

from ex_bench.spike import run_spike


def main() -> None:
    result = run_spike()
    print(result["summary"])
    if not result["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
