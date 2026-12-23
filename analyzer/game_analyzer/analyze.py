"""Run match detectors against a replay, bot log, and lab frames."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from game_analyzer.fights import detect_inefficient_fights
from game_analyzer.frames import load_frames
from game_analyzer.replay_load import load_replay
from game_analyzer.siege import detect_distant_sieges


def _read_text(path: str | Path | None) -> str:
    if path is None:
        return ""
    return Path(path).read_text(encoding="utf-8", errors="ignore")


def analyze_match(
    *,
    replay_path: str | Path | None = None,
    log_path: str | Path | None = None,
    frames_path: str | Path | None = None,
    log_text: str | None = None,
    frames: list[dict[str, Any]] | None = None,
    replay: dict[str, Any] | None = None,
) -> dict[str, Any]:
    notes: list[str] = []
    if log_text is None:
        log_text = _read_text(log_path)
    if frames is None and frames_path is not None:
        frames = load_frames(frames_path)
    if replay is None and replay_path is not None:
        replay = load_replay(replay_path)

    if not log_text:
        notes.append("No bot log was provided. Encounter windows and objectives come from the log.")
    if frames is None:
        notes.append("No lab frames were provided. HP damage is omitted; the log and replay do not record HP.")
    if replay is None:
        notes.append("No replay was provided. Siege positions fall back to frames when those exist.")

    findings = []
    siege_findings = detect_distant_sieges(log_text, frames, replay)
    findings.extend(siege_findings)
    findings.extend(detect_inefficient_fights(log_text, frames, replay))
    if any(finding.get("kind") == "siege_objective_missing" for finding in siege_findings):
        notes.append(
            "No objective was found in the log or frames, so distant sieges could not be judged."
        )
    return {
        "findings": findings,
        "notes": notes,
        "sources": {
            "replay": replay_path is not None or replay is not None,
            "log": bool(log_text),
            "frames": frames is not None,
        },
    }
