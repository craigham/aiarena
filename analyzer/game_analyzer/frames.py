"""Load lab frame files and reconstruct HP trade from sampled health."""

from __future__ import annotations

import gzip
import json
from pathlib import Path
from typing import Any, Iterable

from game_analyzer.costs import (
    STIM_HP,
    is_siege_tank,
    is_sieged_tank,
    is_townhall,
    loops_to_seconds,
    type_name,
)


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


def _point(value: object) -> tuple[float, float] | None:
    if isinstance(value, dict):
        try:
            return float(value["x"]), float(value["y"])
        except (KeyError, TypeError, ValueError):
            return None
    if isinstance(value, (list, tuple)) and len(value) >= 2:
        try:
            return float(value[0]), float(value[1])
        except (TypeError, ValueError):
            return None
    return None


def _unit_point(unit: dict[str, Any]) -> tuple[float, float] | None:
    try:
        return float(unit["x"]), float(unit["y"])
    except (KeyError, TypeError, ValueError):
        return None


def _enemy_units(frame: dict[str, Any]) -> list[dict[str, Any]]:
    seen: set[Any] = set()
    units: list[dict[str, Any]] = []
    for unit in _units(frame, "enemy_visible") + _units(frame, "enemy_snapshot"):
        tag = unit.get("tag")
        if tag in seen:
            continue
        seen.add(tag)
        units.append(unit)
    return units


def _centroid(points: list[tuple[float, float]]) -> tuple[float, float] | None:
    if not points:
        return None
    return (
        sum(point[0] for point in points) / len(points),
        sum(point[1] for point in points) / len(points),
    )


def _closest(
    origin: tuple[float, float],
    units: list[dict[str, Any]],
) -> dict[str, Any] | None:
    best = None
    best_distance = None
    for unit in units:
        point = _unit_point(unit)
        if point is None:
            continue
        distance = ((point[0] - origin[0]) ** 2 + (point[1] - origin[1]) ** 2) ** 0.5
        if best_distance is None or distance < best_distance:
            best = unit
            best_distance = distance
    return best


def _order_target(
    order: dict[str, Any],
    units_by_tag: dict[Any, dict[str, Any]],
) -> tuple[float, float] | None:
    for key in ("target_pos", "target_world_space_pos", "target"):
        point = _point(order.get(key))
        if point is not None:
            return point
    tag = order.get("target_unit_tag")
    if tag is None and isinstance(order.get("target"), int):
        tag = order.get("target")
    unit = units_by_tag.get(tag)
    if unit is None:
        return None
    return _unit_point(unit)


def _order_objective(
    frame: dict[str, Any],
    units_by_tag: dict[Any, dict[str, Any]],
) -> dict[str, Any] | None:
    own_units = _units(frame, "own_units")
    ordered = [unit for unit in own_units if is_sieged_tank(unit.get("unit_type"))]
    ordered.extend(unit for unit in own_units if unit not in ordered)
    for unit in ordered:
        for order in unit.get("orders") or []:
            if not isinstance(order, dict):
                continue
            point = _order_target(order, units_by_tag)
            if point is None:
                continue
            return {
                "x": point[0],
                "y": point[1],
                "objective_id": None,
                "source": "frame_order",
            }
    return None


def _structure_objective(frame: dict[str, Any]) -> dict[str, Any] | None:
    own_points = [
        point
        for unit in _units(frame, "own_units")
        if not unit.get("is_structure")
        for point in [_unit_point(unit)]
        if point is not None
    ]
    origin = _centroid(own_points)
    if origin is None:
        return None

    enemy = _enemy_units(frame)
    townhalls = [unit for unit in enemy if is_townhall(unit.get("unit_type"))]
    structures = [unit for unit in enemy if unit.get("is_structure")]
    chosen = _closest(origin, townhalls)
    source = "enemy_townhall"
    if chosen is None:
        chosen = _closest(origin, structures)
        source = "enemy_structure"
    if chosen is None:
        return None
    point = _unit_point(chosen)
    if point is None:
        return None
    return {
        "x": point[0],
        "y": point[1],
        "objective_id": None,
        "source": source,
    }


def objectives_from_frames(frames: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    objectives: list[dict[str, Any]] = []
    for frame in frames:
        units_by_tag = {
            unit.get("tag"): unit
            for unit in _units(frame, "own_units") + _enemy_units(frame)
        }
        chosen = _order_objective(frame, units_by_tag) or _structure_objective(frame)
        if chosen is None:
            continue
        objectives.append(
            {
                "time": frame_time(frame),
                "x": chosen["x"],
                "y": chosen["y"],
                "objective_id": chosen.get("objective_id"),
                "source": chosen["source"],
                "event": None,
            }
        )
    objectives.sort(key=lambda item: item["time"])
    return objectives


def tank_mode_samples_from_frames(frames: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    samples: list[dict[str, Any]] = []
    for frame in frames:
        time = frame_time(frame)
        for unit in _units(frame, "own_units"):
            unit_type = unit.get("unit_type")
            if not is_siege_tank(unit_type):
                continue
            samples.append(
                {
                    "tag": unit.get("tag"),
                    "time": time,
                    "x": float(unit["x"]),
                    "y": float(unit["y"]),
                    "sieged": is_sieged_tank(unit_type),
                    "source": "frames",
                }
            )
    return samples


def siege_samples_from_frames(frames: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    return [sample for sample in tank_mode_samples_from_frames(frames) if sample["sieged"]]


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
