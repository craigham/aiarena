#!/usr/bin/env python3
"""Run Game Analyzer detectors on one match."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from game_analyzer.analyze import analyze_match


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Find siege and fight shortcomings in one match.")
    parser.add_argument("--match", help="Match id, used only in the report.")
    parser.add_argument("--replay", help="Path to a .SC2Replay or replay dump JSON.")
    parser.add_argument("--log", help="Path to the bot stderr log.")
    parser.add_argument("--frames", help="Path to lab frames.gz / frames.jsonl.gz.")
    parser.add_argument("--out", help="Write JSON findings to this path. Defaults to stdout.")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if not any([args.replay, args.log, args.frames]):
        print("Provide at least one of --replay, --log, or --frames.", file=sys.stderr)
        return 2

    report = analyze_match(replay_path=args.replay, log_path=args.log, frames_path=args.frames)
    if args.match:
        report["match"] = args.match
    text = json.dumps(report, indent=2, sort_keys=True)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
