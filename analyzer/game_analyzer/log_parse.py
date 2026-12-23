"""Parse TBone ENC_EVT / MOVE_EVT lines from a match log."""

from __future__ import annotations

import ast
import re
from typing import Any

_KEY_RE = re.compile(r"(?:(?<=^)|(?<=\s))(\w+)=")
_TIME_PREFIX_RE = re.compile(r"^(?:(\d+):(\d+)\s+)?")

OBJECTIVE_EVENTS = {
    "attack_power_snapshot",
    "march_enemy_front",
    "unit_directive",
    "group_action",
    "bio_screen_decision_snapshot",
    "tank_bio_screen_trail",
}


def _literal(raw: str) -> object:
    stripped = raw.strip()
    try:
        return ast.literal_eval(stripped)
    except TypeError:
        if stripped.startswith("{{") and stripped.endswith("}}"):
            try:
                return ast.literal_eval(stripped[1:-1])
            except (ValueError, SyntaxError, TypeError):
                return raw
        return raw
    except (ValueError, SyntaxError):
        return raw


def parse_kv_payload(payload: str) -> dict[str, object]:
    keys = list(_KEY_RE.finditer(payload))
    out: dict[str, object] = {}
    for idx, match in enumerate(keys):
        key = match.group(1)
        start = match.end()
        end = keys[idx + 1].start() if idx + 1 < len(keys) else len(payload)
        raw = payload[start:end].rstrip()
        out[key] = _literal(raw)
    return out


def _payload_after(line: str, prefix: str) -> str | None:
    idx = line.find(prefix)
    if idx < 0:
        return None
    payload = line[idx + len(prefix) :].strip()
    return payload or None


def parse_prefixed_line(line: str, prefix: str) -> dict[str, object] | None:
    payload = _payload_after(line, prefix)
    if payload is None:
        return None
    rec = parse_kv_payload(payload)
    return rec or None


def _as_float(value: object) -> float | None:
    if isinstance(value, (int, float)):
        return float(value)
    return None


def _point(value: object) -> tuple[float, float] | None:
    if isinstance(value, (list, tuple)) and len(value) >= 2:
        try:
            return float(value[0]), float(value[1])
        except (TypeError, ValueError):
            return None
    return None


def parse_encounters(log_text: str) -> list[dict[str, Any]]:
    started: dict[str, dict[str, Any]] = {}
    ended: dict[str, dict[str, Any]] = {}
    order: list[str] = []

    for line in log_text.splitlines():
        rec = parse_prefixed_line(line, "ENC_EVT")
        if rec is None:
            continue
        event_type = rec.get("event_type")
        encounter_id = rec.get("encounter_id")
        if not isinstance(encounter_id, str):
            continue
        if event_type == "encounter_started":
            started[encounter_id] = rec
            if encounter_id not in order:
                order.append(encounter_id)
        elif event_type == "encounter_ended":
            ended[encounter_id] = rec
            if encounter_id not in order:
                order.append(encounter_id)

    encounters: list[dict[str, Any]] = []
    for encounter_id in order:
        start_rec = started.get(encounter_id, {})
        end_rec = ended.get(encounter_id, {})
        start = _as_float(start_rec.get("game_time"))
        end = _as_float(end_rec.get("game_time"))
        duration = _as_float(end_rec.get("encounter_duration"))
        if start is None and end is not None and duration is not None:
            start = end - duration
        if end is None and start is not None and duration is not None:
            end = start + duration
        if start is None or end is None:
            continue
        encounters.append(
            {
                "encounter_id": encounter_id,
                "start": start,
                "end": end,
                "our_composition": start_rec.get("our_composition") or {},
                "enemy_composition": start_rec.get("enemy_composition") or {},
                "our_units_lost": end_rec.get("our_units_lost") or {},
                "enemy_units_destroyed": end_rec.get("enemy_units_destroyed") or {},
                "our_resources_lost": int(end_rec.get("our_resources_lost") or 0),
                "enemy_resources_destroyed": int(end_rec.get("enemy_resources_destroyed") or 0),
                "efficiency": end_rec.get("efficiency"),
                "outcome": end_rec.get("outcome"),
                "our_power_start": start_rec.get("our_power_start"),
                "location": start_rec.get("location"),
            }
        )
    return encounters


def _objective_from_record(rec: dict[str, object]) -> dict[str, Any] | None:
    time = _as_float(rec.get("game_time"))
    if time is None:
        return None

    point = _point(rec.get("target"))
    source = "target"
    if point is None:
        point = _point(rec.get("enemy_focus_point"))
        source = "enemy_focus_point"
    if point is None:
        point = _point(rec.get("trail_target"))
        source = "trail_target"
    if point is None and rec.get("event") == "march_enemy_front":
        x = _as_float(rec.get("x"))
        y = _as_float(rec.get("y"))
        if x is not None and y is not None:
            point = (x, y)
            source = "march_enemy_front"
    if point is None:
        return None

    objective_id = rec.get("objective_id")
    return {
        "time": time,
        "x": point[0],
        "y": point[1],
        "objective_id": objective_id if isinstance(objective_id, str) else None,
        "source": source,
        "event": rec.get("event"),
    }


def parse_objectives(log_text: str) -> list[dict[str, Any]]:
    objectives: list[dict[str, Any]] = []
    for line in log_text.splitlines():
        rec = parse_prefixed_line(line, "MOVE_EVT")
        if rec is None:
            continue
        event = rec.get("event")
        if event not in OBJECTIVE_EVENTS and "target" not in rec and "objective_id" not in rec:
            continue
        objective = _objective_from_record(rec)
        if objective is not None:
            objectives.append(objective)
    objectives.sort(key=lambda item: item["time"])
    return objectives


def parse_enc_objectives(log_text: str) -> list[dict[str, Any]]:
    """Encounter open locations. These are own-army centroids, used only as a last log fallback."""
    objectives: list[dict[str, Any]] = []
    for line in log_text.splitlines():
        rec = parse_prefixed_line(line, "ENC_EVT")
        if rec is None or rec.get("event_type") != "encounter_started":
            continue
        time = _as_float(rec.get("game_time"))
        point = _point(rec.get("location"))
        if time is None or point is None:
            continue
        encounter_id = rec.get("encounter_id")
        objectives.append(
            {
                "time": time,
                "x": point[0],
                "y": point[1],
                "objective_id": encounter_id if isinstance(encounter_id, str) else None,
                "source": "enc_location",
                "event": "encounter_started",
            }
        )
    objectives.sort(key=lambda item: item["time"])
    return objectives


def objective_at(objectives: list[dict[str, Any]], time: float) -> dict[str, Any] | None:
    current = None
    for objective in objectives:
        if objective["time"] <= time + 0.5:
            current = objective
            continue
        if current is None and objective["time"] - time <= 5.0:
            return objective
        break
    return current
