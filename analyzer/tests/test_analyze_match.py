import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ANALYZER = Path(__file__).resolve().parents[1]
CLI = ANALYZER / "analyze_match.py"


LOG = """
06:40 MOVE_EVT event='attack_power_snapshot' game_time=400.0 iteration=8960 target=(93.0, 143.0)
07:02 ENC_EVT encounter_id='enc:000004' event_type='encounter_started' game_time=422.14 our_composition={'MARINE': 39, 'SIEGETANK': 3}
07:31 ENC_EVT efficiency=0.663 encounter_id='enc:000004' enemy_resources_destroyed=1475 event_type='encounter_ended' game_time=451.25 our_resources_lost=2225 our_units_lost={'MARINE': 28, 'SIEGETANKSIEGED': 3} outcome='unfavorable'
"""

FRAMES = "\n".join(
    [
        json.dumps({"kind": "header", "format_version": 1}),
        json.dumps(
            {
                "kind": "frame",
                "game_loop": 8960,
                "own_units": [
                    {
                        "tag": 101,
                        "unit_type": 32,
                        "x": 70.0,
                        "y": 143.0,
                        "health": 175.0,
                        "health_max": 175.0,
                        "shield": 0.0,
                        "shield_max": 0.0,
                    }
                ],
                "enemy_visible": [],
                "enemy_snapshot": [],
            }
        ),
    ]
)


class AnalyzeMatchCliTest(unittest.TestCase):
    def test_cli_reports_both_detectors_for_one_match(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            log_path = Path(tmp) / "match.log"
            frames_path = Path(tmp) / "frames.jsonl"
            log_path.write_text(LOG, encoding="utf-8")
            frames_path.write_text(FRAMES, encoding="utf-8")
            result = subprocess.run(
                [
                    sys.executable,
                    str(CLI),
                    "--match",
                    "2196",
                    "--log",
                    str(log_path),
                    "--frames",
                    str(frames_path),
                ],
                check=True,
                capture_output=True,
                text=True,
            )
        report = json.loads(result.stdout)
        kinds = {finding["kind"] for finding in report["findings"]}
        self.assertEqual(report["match"], "2196")
        self.assertIn("distant_siege", kinds)
        self.assertIn("inefficient_fight", kinds)
        fight = next(finding for finding in report["findings"] if finding["kind"] == "inefficient_fight")
        self.assertNotIn("hp", fight["trade"])


if __name__ == "__main__":
    unittest.main()
