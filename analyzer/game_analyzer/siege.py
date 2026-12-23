"""Flag Siege Tanks that sieged too far from the current objective."""

from __future__ import annotations

import math
from typing import Any

from game_analyzer.costs import DISTANT_SIEGE_DISTANCE
from game_analyzer.frames import (
    objectives_from_frames,
    siege_samples_from_frames,
    tank_mode_samples_from_frames,
)
from game_analyzer.log_parse import objective_at, parse_enc_objectives, parse_objectives
from game_analyzer.replay_load import siege_samples_from_replay, tank_mode_samples_from_replay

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


def _objective_payload(objective: dict[str, Any]) -> dict[str, Any]:
    return {
        "x": objective["x"],
        "y": objective["y"],
        "objective_id": objective.get("objective_id"),
        "source": objective.get("source"),
        "time": objective.get("time"),
    }


def _finding_from_span(span: dict[str, Any]) -> dict[str, Any] | None:
    if span.get("objective") is None or span["distance"] <= DISTANT_SIEGE_DISTANCE:
        return None
    return {
        "kind": "distant_siege",
        "tank": span["tank"],
        "start": span["start"],
        "end": span["end"],
        "distance": span["distance"],
        "objective": span["objective"],
        "position_source": span["position_source"],
    }


def detect_distant_sieges(
    log_text: str,
    frames: list[dict[str, Any]] | None,
    replay: dict[str, Any] | None,
) -> list[dict[str, Any]]:
    samples = siege_samples_from_frames(frames or [])
    mode_samples = tank_mode_samples_from_frames(frames or [])
    position_source = "frames"
    if not samples:
        samples = siege_samples_from_replay(replay)
        mode_samples = tank_mode_samples_from_replay(replay)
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
        finding = _finding_from_span(span)
        if finding is not None:
            findings.append(finding)

    mode_samples = sorted(mode_samples, key=lambda item: (item["time"], item["tag"] or 0))
    judged = 0

    for sample in mode_samples:
        tag = sample["tag"]
        if not sample.get("sieged"):
            close_span(tag)
            continue

        current = open_span.get(tag)
        if current is None:
            open_span[tag] = {
                "tank": tag,
                "start": round(sample["time"], 2),
                "end": round(sample["time"], 2),
                "distance": 0.0,
                "objective": None,
                "position_source": sample.get("source") or position_source,
            }
            current = open_span[tag]
        else:
            current["end"] = round(sample["time"], 2)

        objective = best_objective_at(sources, sample["time"])
        if objective is None:
            continue
        judged += 1
        distance = _distance(sample["x"], sample["y"], objective["x"], objective["y"])
        if current["objective"] is None or distance > current["distance"]:
            current["distance"] = round(distance, 2)
            current["objective"] = _objective_payload(objective)

    for tag in list(open_span):
        close_span(tag)

    if judged == 0:
        return [_missing_objective_finding(len(samples))]

    findings.sort(key=lambda item: (item["start"], item["tank"] or 0))
    return findings
