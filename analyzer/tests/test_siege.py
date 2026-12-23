import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from game_analyzer.siege import detect_distant_sieges


OBJECTIVE_LOG = """
06:40 MOVE_EVT event='attack_power_snapshot' game_time=400.0 iteration=8960 target=(93.0, 143.0)
"""

NO_MOVE_EVT_LOG = """
06:40 ENC_EVT encounter_id='enc:000001' event_type='encounter_started' game_time=400.0 location=[80.0, 120.0]
"""

NO_OBJECTIVE_LOG = """
06:40 ENC_EVT encounter_id='enc:000001' event_type='encounter_started' game_time=400.0
"""


def _frame(game_loop: int, tanks: list[dict], enemy: list[dict] | None = None) -> dict:
    return {
        "kind": "frame",
        "game_loop": game_loop,
        "own_units": tanks,
        "enemy_visible": enemy or [],
        "enemy_snapshot": [],
    }


def _sieged_tank(tag: int, x: float, y: float) -> dict:
    return {
        "tag": tag,
        "unit_type": 32,
        "x": x,
        "y": y,
        "health": 175.0,
        "health_max": 175.0,
        "shield": 0.0,
        "shield_max": 0.0,
    }


def _nexus(tag: int, x: float, y: float) -> dict:
    return {
        "tag": tag,
        "unit_type": 59,
        "x": x,
        "y": y,
        "health": 1000.0,
        "health_max": 1000.0,
        "shield": 1000.0,
        "shield_max": 1000.0,
        "is_structure": True,
    }


class DistantSiegeDetectorTest(unittest.TestCase):
    def test_flags_tank_sieged_beyond_objective_range(self) -> None:
        frames = [_frame(8960, [_sieged_tank(101, 70.0, 143.0)])]
        findings = detect_distant_sieges(log_text=OBJECTIVE_LOG, frames=frames, replay=None)

        self.assertEqual(len(findings), 1)
        finding = findings[0]
        self.assertEqual(finding["kind"], "distant_siege")
        self.assertEqual(finding["tank"], 101)
        self.assertAlmostEqual(finding["start"], 400.0, places=2)
        self.assertAlmostEqual(finding["end"], 400.0, places=2)
        self.assertAlmostEqual(finding["distance"], 23.0, places=2)
        self.assertNotIn("samples", finding)
        self.assertNotIn("tank_position", finding)
        self.assertEqual(finding["objective"]["x"], 93.0)
        self.assertEqual(finding["objective"]["y"], 143.0)
        self.assertEqual(finding["position_source"], "frames")

    def test_does_not_flag_tank_sieged_in_range_of_objective(self) -> None:
        frames = [_frame(8960, [_sieged_tank(101, 93.0, 132.0)])]
        findings = detect_distant_sieges(log_text=OBJECTIVE_LOG, frames=frames, replay=None)
        self.assertEqual(findings, [])

    def test_flags_far_tank_when_log_has_no_move_evt(self) -> None:
        frames = [_frame(8960, [_sieged_tank(101, 70.0, 143.0)], [_nexus(9, 93.0, 143.0)])]
        findings = detect_distant_sieges(log_text=NO_MOVE_EVT_LOG, frames=frames, replay=None)

        self.assertEqual(len(findings), 1)
        finding = findings[0]
        self.assertEqual(finding["kind"], "distant_siege")
        self.assertEqual(finding["tank"], 101)
        self.assertAlmostEqual(finding["distance"], 23.0, places=2)
        self.assertEqual(finding["objective"]["x"], 93.0)
        self.assertEqual(finding["objective"]["y"], 143.0)
        self.assertEqual(finding["objective"]["source"], "enemy_townhall")
        self.assertEqual(finding["position_source"], "frames")

    def test_uses_enc_location_when_frames_have_no_objective(self) -> None:
        frames = [_frame(8960, [_sieged_tank(101, 40.0, 120.0)])]
        findings = detect_distant_sieges(log_text=NO_MOVE_EVT_LOG, frames=frames, replay=None)

        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["kind"], "distant_siege")
        self.assertEqual(findings[0]["objective"]["source"], "enc_location")
        self.assertAlmostEqual(findings[0]["objective"]["x"], 80.0)
        self.assertAlmostEqual(findings[0]["distance"], 40.0, places=2)

    def test_reports_when_no_objective_exists(self) -> None:
        frames = [_frame(8960, [_sieged_tank(101, 70.0, 143.0)])]
        findings = detect_distant_sieges(log_text=NO_OBJECTIVE_LOG, frames=frames, replay=None)

        self.assertEqual(len(findings), 1)
        finding = findings[0]
        self.assertEqual(finding["kind"], "siege_objective_missing")
        self.assertEqual(finding["reason"], "no_objective")
        self.assertIn("No objective", finding["message"])
        self.assertEqual(finding["sieged_tank_samples"], 1)

    def test_uses_replay_positions_when_frames_are_absent(self) -> None:
        replay = {
            "siege_samples": [
                {
                    "tag": 202,
                    "time": 400.0,
                    "x": 60.0,
                    "y": 143.0,
                    "sieged": True,
                }
            ]
        }
        findings = detect_distant_sieges(log_text=OBJECTIVE_LOG, frames=None, replay=replay)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["tank"], 202)
        self.assertAlmostEqual(findings[0]["distance"], 33.0, places=2)
        self.assertEqual(findings[0]["position_source"], "replay")

    def test_reports_one_finding_per_tank_siege_span(self) -> None:
        frames = [
            _frame(8960, [_sieged_tank(101, 70.0, 143.0)]),
            _frame(8964, [_sieged_tank(101, 69.0, 143.0)]),
            _frame(8968, [_sieged_tank(101, 68.0, 143.0)]),
        ]
        findings = detect_distant_sieges(log_text=OBJECTIVE_LOG, frames=frames, replay=None)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["tank"], 101)

    def test_collapses_many_samples_of_one_siege_into_one_finding(self) -> None:
        frames = [
            _frame(8960 + index * 50, [_sieged_tank(101, 70.0 - index * 0.1, 143.0)])
            for index in range(30)
        ]
        findings = detect_distant_sieges(log_text=OBJECTIVE_LOG, frames=frames, replay=None)

        self.assertEqual(len(findings), 1)
        finding = findings[0]
        self.assertEqual(finding["kind"], "distant_siege")
        self.assertEqual(finding["tank"], 101)
        self.assertAlmostEqual(finding["start"], 400.0, places=2)
        self.assertGreater(finding["end"], finding["start"])
        self.assertAlmostEqual(finding["distance"], 25.9, places=2)
        self.assertEqual(finding["objective"]["x"], 93.0)
        self.assertEqual(finding["objective"]["y"], 143.0)
        self.assertNotIn("samples", finding)
        self.assertNotIn("tank_position", finding)


if __name__ == "__main__":
    unittest.main()
