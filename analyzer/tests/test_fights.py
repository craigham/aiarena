import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from game_analyzer.fights import detect_inefficient_fights


INEFFICIENT_LOG = """
07:02 ENC_EVT encounter_id='enc:000004' enemy_composition={'ZEALOT': 2, 'SENTRY': 1} event_type='encounter_started' game_time=422.14 iteration=9456 location=[93.0, 143.0] our_composition={'MARINE': 39, 'MARAUDER': 4, 'MEDIVAC': 2, 'SIEGETANK': 2, 'SIEGETANKSIEGED': 1} our_power_start=48.0
07:31 ENC_EVT efficiency=0.663 encounter_duration=29.11 encounter_id='enc:000004' enemy_resources_destroyed=1475 enemy_units_destroyed={'ZEALOT': 10, 'SENTRY': 2, 'STALKER': 1} event_type='encounter_ended' game_time=451.25 iteration=10108 our_resources_lost=2225 our_units_lost={'MARINE': 28, 'SIEGETANKSIEGED': 3} outcome='unfavorable'
"""

EFFICIENT_LOG = """
05:00 ENC_EVT encounter_id='enc:000001' enemy_composition={'ZEALOT': 8} event_type='encounter_started' game_time=300.0 iteration=6720 location=[50.0, 50.0] our_composition={'MARINE': 20, 'MARAUDER': 4} our_power_start=30.0
05:12 ENC_EVT efficiency=1.6 encounter_duration=12.0 encounter_id='enc:000001' enemy_resources_destroyed=800 enemy_units_destroyed={'ZEALOT': 8} event_type='encounter_ended' game_time=312.0 iteration=6988 our_resources_lost=500 our_units_lost={'MARINE': 10} outcome='favorable'
"""


def _unit(tag: int, unit_type: int, health: float, shield: float = 0.0, health_max: float | None = None) -> dict:
    return {
        "tag": tag,
        "unit_type": unit_type,
        "x": 93.0,
        "y": 143.0,
        "health": health,
        "health_max": health if health_max is None else health_max,
        "shield": shield,
        "shield_max": shield,
        "is_structure": unit_type in {59},
    }


def _frame(game_loop: int, own: list[dict], enemy: list[dict]) -> dict:
    return {
        "kind": "frame",
        "game_loop": game_loop,
        "own_units": own,
        "enemy_visible": enemy,
        "enemy_snapshot": [],
    }


class InefficientFightDetectorTest(unittest.TestCase):
    def test_flags_resource_trade_worse_than_units_committed(self) -> None:
        findings = detect_inefficient_fights(log_text=INEFFICIENT_LOG, frames=None, replay=None)
        self.assertEqual(len(findings), 1)
        finding = findings[0]
        self.assertEqual(finding["kind"], "inefficient_fight")
        self.assertAlmostEqual(finding["start"], 422.14, places=2)
        self.assertAlmostEqual(finding["end"], 451.25, places=2)
        self.assertEqual(finding["units"]["ours"]["MARINE"], 39)
        self.assertEqual(finding["units"]["lost"]["MARINE"], 28)
        self.assertEqual(finding["trade"]["resource"]["our_resources_lost"], 2225)
        self.assertEqual(finding["trade"]["resource"]["enemy_resources_destroyed"], 1475)
        self.assertNotIn("hp", finding["trade"])
        self.assertEqual(finding["trade"]["damage_source"], None)

    def test_does_not_flag_favorable_resource_trade(self) -> None:
        findings = detect_inefficient_fights(log_text=EFFICIENT_LOG, frames=None, replay=None)
        self.assertEqual(findings, [])

    def test_reads_hp_trade_from_frames_and_omits_invented_damage(self) -> None:
        frames = [
            _frame(9456, [_unit(1, 48, 55.0, health_max=55.0)], [_unit(9, 73, 100.0, 50.0, health_max=100.0)]),
            _frame(9460, [_unit(1, 48, 40.0, health_max=55.0)], [_unit(9, 73, 80.0, 50.0, health_max=100.0)]),
            _frame(10108, [_unit(1, 48, 40.0, health_max=55.0)], [_unit(9, 73, 80.0, 50.0, health_max=100.0)]),
        ]
        findings = detect_inefficient_fights(log_text=INEFFICIENT_LOG, frames=frames, replay=None)
        self.assertEqual(len(findings), 1)
        hp = findings[0]["trade"]["hp"]
        self.assertEqual(findings[0]["trade"]["damage_source"], "frames")
        self.assertAlmostEqual(hp["taken"], 15.0, places=2)
        self.assertAlmostEqual(hp["dealt"], 20.0, places=2)

    def test_does_not_treat_stim_hp_as_damage_taken(self) -> None:
        frames = [
            _frame(9456, [_unit(1, 48, 55.0, health_max=55.0)], [_unit(9, 73, 100.0, 50.0, health_max=100.0)]),
            _frame(9460, [_unit(1, 48, 45.0, health_max=55.0)], [_unit(9, 73, 100.0, 50.0, health_max=100.0)]),
            _frame(10108, [_unit(1, 48, 20.0, health_max=55.0)], [_unit(9, 73, 10.0, 0.0, health_max=100.0)]),
        ]
        findings = detect_inefficient_fights(log_text=INEFFICIENT_LOG, frames=frames, replay=None)
        hp = findings[0]["trade"]["hp"]
        self.assertAlmostEqual(hp["taken"], 25.0, places=2)
        self.assertAlmostEqual(hp["dealt"], 140.0, places=2)

    def test_flags_hp_trade_worse_than_committed_army_when_frames_exist(self) -> None:
        log = """
05:00 ENC_EVT encounter_id='enc:000002' enemy_composition={'STALKER': 4} event_type='encounter_started' game_time=300.0 iteration=6720 location=[40.0, 40.0] our_composition={'MARINE': 12} our_power_start=18.0
05:10 ENC_EVT efficiency=1.0 encounter_duration=10.0 encounter_id='enc:000002' enemy_resources_destroyed=600 enemy_units_destroyed={'STALKER': 4} event_type='encounter_ended' game_time=310.0 iteration=6944 our_resources_lost=600 our_units_lost={'MARINE': 12} outcome='neutral'
"""
        marines_start = [_unit(tag, 48, 55.0, health_max=55.0) for tag in range(1, 13)]
        marines_end = [_unit(tag, 48, 5.0, health_max=55.0) for tag in range(1, 13)]
        frames = [
            _frame(6720, marines_start, [_unit(90, 74, 80.0, 80.0, health_max=80.0)]),
            _frame(6944, marines_end, [_unit(90, 74, 70.0, 80.0, health_max=80.0)]),
        ]
        findings = detect_inefficient_fights(log_text=log, frames=frames, replay=None)
        self.assertEqual(len(findings), 1)
        self.assertGreater(findings[0]["trade"]["hp"]["taken"], findings[0]["trade"]["hp"]["dealt"])


if __name__ == "__main__":
    unittest.main()
