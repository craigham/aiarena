"""Flag Siege Tanks that sieged too far from the current objective."""

from __future__ import annotations

import math
from typing import Any

from game_analyzer.costs import DISTANT_SIEGE_DISTANCE
from game_analyzer.frames import objectives_from_frames, siege_samples_from_frames
from game_analyzer.log_parse import objective_at, parse_enc_objectives, parse_objectives
from game_analyzer.replay_load import siege_samples_from_replay

MISSING_OBJECTIVE_MESSAGE = (
    "No objective was found in the log or frames, so distant sieges could not be judged."
)


def _distance(ax: float, ay: float, bx: float, by: float) -> float:
    return math.hypot(ax - bx, ay - by)


def collect_objective_sources(
    log_text: str,
    frames: list[dict[str, Any]] | None,
) -> list[list[dict[str, Any]]]:
    """Best objective first: MOVE_EVT, then frames, then ENC_EVT location."""
    return [
        parse_objectives(log_text or ""),
        objectives_from_frames(frames or []),
        parse_enc_objectives(log_text or ""),
    ]


def best_objective_at(
    sources: list[list[dict[str, Any]]],
    time: float,
) -> dict[str, Any] | None:
    for objectives in sources:
        objective = objective_at(objectives, time)
        if objective is not None:
            return objective
    return None


def _missing_objective_finding(sample_count: int) -> dict[str, Any]:
    return {
        "kind": "siege_objective_missing",
        "reason": "no_objective",
        "message": MISSING_OBJECTIVE_MESSAGE,
        "sieged_tank_samples": sample_count,
    }


def detect_distant_sieges(
    log_text: str,
    frames: list[dict[str, Any]] | None,
    replay: dict[str, Any] | None,
) -> list[dict[str, Any]]:
    samples = siege_samples_from_frames(frames or [])
    position_source = "frames"
    if not samples:
        samples = siege_samples_from_replay(replay)
        position_source = "replay"
    if not samples:
        return []

    sources = collect_objective_sources(log_text, frames)
    if not any(sources):
        return [_missing_objective_finding(len(samples))]

    findings: list[dict[str, Any]] = []
    open_span: dict[Any, dict[str, Any]] = {}

    def close_span(tag: Any) -> None:
        span = open_span.pop(tag, None)
        if span is None:
            return
        findings.append(span)

    samples = sorted(samples, key=lambda item: (item["time"], item["tag"] or 0))
    last_seen: dict[Any, float] = {}
    judged = 0

    for sample in samples:
        tag = sample["tag"]
        objective = best_objective_at(sources, sample["time"])
        if objective is None:
            close_span(tag)
            continue
        judged += 1
        distance = _distance(sample["x"], sample["y"], objective["x"], objective["y"])
        previous_time = last_seen.get(tag)
        last_seen[tag] = sample["time"]
        if previous_time is not None and sample["time"] - previous_time > 2.0:
            close_span(tag)

        if distance <= DISTANT_SIEGE_DISTANCE:
            close_span(tag)
            continue

        current = open_span.get(tag)
        if current is None:
            open_span[tag] = {
                "kind": "distant_siege",
                "tank": tag,
                "time": round(sample["time"], 2),
                "distance": round(distance, 2),
                "objective": {
                    "x": objective["x"],
                    "y": objective["y"],
                    "objective_id": objective.get("objective_id"),
                    "source": objective.get("source"),
                    "time": objective.get("time"),
                },
                "tank_position": {"x": sample["x"], "y": sample["y"]},
                "position_source": sample.get("source") or position_source,
            }
            continue
        if distance > current["distance"]:
            current["distance"] = round(distance, 2)
            current["time"] = round(sample["time"], 2)
            current["tank_position"] = {"x": sample["x"], "y": sample["y"]}
            current["objective"] = {
                "x": objective["x"],
                "y": objective["y"],
                "objective_id": objective.get("objective_id"),
                "source": objective.get("source"),
                "time": objective.get("time"),
            }

    for tag in list(open_span):
        close_span(tag)

    if judged == 0:
        return [_missing_objective_finding(len(samples))]

    findings.sort(key=lambda item: (item["time"], item["tank"] or 0))
    return findings
