"""Load siege samples, deaths, and positions from a replay dump."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

from game_analyzer.costs import is_siege_tank, is_sieged_tank

ANALYZER_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = ANALYZER_DIR.parent
DUMP_SCRIPT = ANALYZER_DIR / "dump_replay.mjs"
REPLAY_DIR = REPO_ROOT / "replay"


def load_replay(path: str | Path) -> dict[str, Any]:
    replay_path = Path(path)
    if replay_path.suffix.lower() == ".json":
        return json.loads(replay_path.read_text(encoding="utf-8"))

    result = subprocess.run(
        ["node", str(DUMP_SCRIPT), str(replay_path.resolve())],
        check=False,
        capture_output=True,
        text=True,
        cwd=str(REPLAY_DIR),
    )
    if result.returncode != 0:
        detail = (result.stderr or result.stdout or "replay dump failed").strip()
        raise RuntimeError(f"Could not read replay {replay_path}: {detail}")
    return json.loads(result.stdout)


def siege_samples_from_replay(replay: dict[str, Any] | None) -> list[dict[str, Any]]:
    if not replay:
        return []
    samples = []
    for sample in replay.get("siege_samples") or []:
        samples.append(
            {
                "tag": sample.get("tag"),
                "time": float(sample["time"]),
                "x": float(sample["x"]),
                "y": float(sample["y"]),
                "sieged": bool(sample.get("sieged", True)),
                "source": "replay",
            }
        )
    return samples


def tank_mode_samples_from_replay(replay: dict[str, Any] | None) -> list[dict[str, Any]]:
    if not replay:
        return []
    samples: list[dict[str, Any]] = []
    for position in replay.get("positions") or []:
        unit_type = position.get("type")
        if not is_siege_tank(unit_type):
            continue
        samples.append(
            {
                "tag": position.get("tag"),
                "time": float(position["time"]),
                "x": float(position["x"]),
                "y": float(position["y"]),
                "sieged": is_sieged_tank(unit_type),
                "source": "replay",
            }
        )
    if samples:
        return samples
    return siege_samples_from_replay(replay)
