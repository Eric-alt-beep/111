"""Command-line interface for BarCheck."""

import argparse
import json
import sys
from pathlib import Path

from .core import audit


def terminal_text(value):
    return "".join(char if char.isprintable() else ascii(char)[1:-1] for char in str(value))


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="barcheck",
        description="Check a daily market-price CSV before backtesting.",
    )
    parser.add_argument("file", type=Path, help="input CSV (UTF-8, comma-separated)")
    parser.add_argument("--wide", action="store_true", help="read Date,TICKER1,TICKER2,...")
    parser.add_argument("--json", action="store_true", help="print the full report as JSON")
    parser.add_argument("--strict", action="store_true", help="fail on warnings as well as errors")
    args = parser.parse_args(argv)

    try:
        report = audit(args.file, wide=args.wide)
    except (OSError, ValueError) as exc:
        print(f"barcheck: {exc}", file=sys.stderr)
        return 2

    counts = report["counts"]
    if args.json:
        print(json.dumps(report, ensure_ascii=True, indent=2, allow_nan=False))
    else:
        print(f"Rows: {report['rows']} | Symbols: {len(report['symbols'])} | "
              f"Errors: {counts['error']} | Warnings: {counts['warning']}")
        for issue in report["issues"][:25]:
            where = " / ".join(terminal_text(issue[key]) for key in ("symbol", "field")
                               if issue.get(key))
            print(f"line {issue['line']}  {issue['severity'].upper()}  {issue['code']}  "
                  f"{where}  {terminal_text(issue['message'])}")
        if len(report["issues"]) > 25:
            print("Showing the first 25 findings. Use --json for the full report.")
    return int(bool(counts["error"] or (args.strict and counts["warning"])))


if __name__ == "__main__":
    raise SystemExit(main())
