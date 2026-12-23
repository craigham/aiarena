"""Load lab frame files and reconstruct HP trade from sampled health."""

from __future__ import annotations

import gzip
import json
from pathlib import Path
from typing import Any, Iterable

from game_analyzer.costs import STIM_HP, is_sieged_tank, loops_to_seconds, type_name


def _open_text(path: Path):
    raw = path.read_bytes()
    if raw[:2] == b"\x1f\x8b":
        return gzip.decompress(raw).decode("utf-8")
    return raw.decode("utf-8")


def load_frames(path: str | Path) -> list[dict[str, Any]]:
    text = _open_text(Path(path))
    frames: list[dict[str, Any]] = []
    for line in text.splitlines():
        if not line.strip():
            continue
        rec = json.loads(line)
        if rec.get("kind") == "header":
            continue
        frames.append(rec)
    return frames


def frame_time(frame: dict[str, Any]) -> float:
    if "game_time" in frame:
        return float(frame["game_time"])
    return loops_to_seconds(float(frame.get("game_loop") or 0))


def _units(frame: dict[str, Any], key: str) -> list[dict[str, Any]]:
    value = frame.get(key) or []
    return list(value)


def siege_samples_from_frames(frames: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    samples: list[dict[str, Any]] = []
    for frame in frames:
        time = frame_time(frame)
        for unit in _units(frame, "own_units"):
            if not is_sieged_tank(unit.get("unit_type")):
                continue
            samples.append(
                {
                    "tag": unit.get("tag"),
                    "time": time,
                    "x": float(unit["x"]),
                    "y": float(unit["y"]),
                    "sieged": True,
                    "source": "frames",
                }
            )
    return samples


def _pool(unit: dict[str, Any]) -> float:
    return float(unit.get("health") or 0.0) + float(unit.get("shield") or 0.0)


def _is_stim_drop(unit_type: object, drop: float, previous: dict[str, Any], current: dict[str, Any]) -> bool:
    stim = STIM_HP.get(unit_type)
    if stim is None:
        stim = STIM_HP.get(type_name(unit_type))
    if stim is None:
        return False
    if abs(drop - stim) > 0.01:
        return False
    prev_max = float(previous.get("health_max") or 0.0)
    curr_max = float(current.get("health_max") or 0.0)
    return abs(prev_max - curr_max) < 0.01


def hp_trade_in_window(
    frames: list[dict[str, Any]],
    start: float,
    end: float,
    replay_deaths: list[dict[str, Any]] | None = None,
) -> dict[str, float]:
    """Sum observed HP+shield drops inside [start, end]. Damage comes only from frames."""
    deaths_by_tag = {}
    if replay_deaths:
        for death in replay_deaths:
            deaths_by_tag.setdefault(death.get("tag"), []).append(death)

    previous_own: dict[Any, dict[str, Any]] = {}
    previous_enemy: dict[Any, dict[str, Any]] = {}
    taken = 0.0
    dealt_army = 0.0
    dealt_structure = 0.0

    window_frames = [frame for frame in frames if start - 0.25 <= frame_time(frame) <= end + 0.25]
    if not window_frames:
        return {
            "dealt": 0.0,
            "taken": 0.0,
            "dealt_army": 0.0,
            "dealt_structure": 0.0,
        }

    def ingest(store: dict[Any, dict[str, Any]], units: list[dict[str, Any]], is_own: bool) -> None:
        nonlocal taken, dealt_army, dealt_structure
        seen = set()
        for unit in units:
            tag = unit.get("tag")
            seen.add(tag)
            prev = store.get(tag)
            store[tag] = unit
            if prev is None:
                continue
            drop = _pool(prev) - _pool(unit)
            if drop <= 0:
                continue
            if is_own and _is_stim_drop(unit.get("unit_type"), float(prev.get("health") or 0) - float(unit.get("health") or 0), prev, unit):
                continue
            if is_own:
                taken += drop
            elif unit.get("is_structure"):
                dealt_structure += drop
            else:
                dealt_army += drop

        missing = [tag for tag in list(store) if tag not in seen]
        for tag in missing:
            prev = store.pop(tag)
            death_match = False
            for death in deaths_by_tag.get(tag, []):
                if start - 1.0 <= float(death.get("time") or 0) <= end + 1.0:
                    death_match = True
                    break
            if not death_match:
                continue
            remaining = _pool(prev)
            if remaining <= 0:
                continue
            if is_own:
                taken += remaining
            elif prev.get("is_structure"):
                dealt_structure += remaining
            else:
                dealt_army += remaining

    for frame in window_frames:
        ingest(previous_own, _units(frame, "own_units"), True)
        enemy = _units(frame, "enemy_visible") + _units(frame, "enemy_snapshot")
        ingest(previous_enemy, enemy, False)

    return {
        "dealt": round(dealt_army + dealt_structure, 2),
        "taken": round(taken, 2),
        "dealt_army": round(dealt_army, 2),
        "dealt_structure": round(dealt_structure, 2),
    }
