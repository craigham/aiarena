"""Flag encounter windows whose trade is clearly worse than the units committed."""

from __future__ import annotations

from typing import Any

from game_analyzer.costs import composition_cost
from game_analyzer.frames import frame_time, hp_trade_in_window
from game_analyzer.log_parse import parse_encounters

MIN_RESOURCE_LOSS = 400
RESOURCE_TRADE_RATIO = 1.25
COMMITTED_LOSS_SHARE = 0.4
MIN_HP_TAKEN = 200.0
HP_TRADE_RATIO = 1.25


def _resource_trade_is_poor(encounter: dict[str, Any], committed: int) -> bool:
    lost = int(encounter.get("our_resources_lost") or 0)
    destroyed = int(encounter.get("enemy_resources_destroyed") or 0)
    if lost < MIN_RESOURCE_LOSS:
        return False
    if committed > 0 and lost < committed * COMMITTED_LOSS_SHARE:
        return False
    return lost > destroyed * RESOURCE_TRADE_RATIO


def _frames_cover_window(frames: list[dict[str, Any]], start: float, end: float) -> bool:
    return any(start - 0.25 <= frame_time(frame) <= end + 0.25 for frame in frames)


def _hp_trade_is_poor(hp: dict[str, float], committed_hp_floor: float) -> bool:
    taken = float(hp.get("taken") or 0.0)
    dealt = float(hp.get("dealt") or 0.0)
    if taken < max(MIN_HP_TAKEN, committed_hp_floor * 0.25):
        return False
    return taken > dealt * HP_TRADE_RATIO


def detect_inefficient_fights(
    log_text: str,
    frames: list[dict[str, Any]] | None,
    replay: dict[str, Any] | None,
) -> list[dict[str, Any]]:
    encounters = parse_encounters(log_text or "")
    findings: list[dict[str, Any]] = []
    deaths = (replay or {}).get("deaths") or []

    for encounter in encounters:
        committed = composition_cost(encounter.get("our_composition") or {})
        resource = {
            "our_resources_lost": int(encounter.get("our_resources_lost") or 0),
            "enemy_resources_destroyed": int(encounter.get("enemy_resources_destroyed") or 0),
            "efficiency": encounter.get("efficiency"),
            "committed_resources": committed,
            "outcome": encounter.get("outcome"),
        }
        trade: dict[str, Any] = {
            "resource": resource,
            "damage_source": None,
        }
        hp = None
        if frames and _frames_cover_window(frames, encounter["start"], encounter["end"]):
            hp = hp_trade_in_window(frames, encounter["start"], encounter["end"], deaths)
            trade["hp"] = hp
            trade["damage_source"] = "frames"

        poor_resources = _resource_trade_is_poor(encounter, committed)
        poor_hp = bool(hp) and _hp_trade_is_poor(hp, float(committed))
        if not poor_resources and not poor_hp:
            continue

        reasons = []
        if poor_resources:
            reasons.append("resource_trade")
        if poor_hp:
            reasons.append("hp_trade")

        findings.append(
            {
                "kind": "inefficient_fight",
                "encounter_id": encounter["encounter_id"],
                "start": encounter["start"],
                "end": encounter["end"],
                "units": {
                    "ours": encounter.get("our_composition") or {},
                    "enemy": encounter.get("enemy_composition") or {},
                    "lost": encounter.get("our_units_lost") or {},
                    "destroyed": encounter.get("enemy_units_destroyed") or {},
                },
                "trade": trade,
                "reasons": reasons,
            }
        )
    return findings
