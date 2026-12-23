import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from game_analyzer.log_parse import parse_enc_objectives, parse_encounters, parse_objectives, parse_kv_payload


class LogParseTest(unittest.TestCase):
    def test_parses_sorted_enc_evt_fields_and_double_braced_dicts(self) -> None:
        payload = (
            "encounter_id='enc:000001' enemy_composition={{'ZEALOT': 7}} "
            "event_type='encounter_started' our_composition={{'MARINE': 32}}"
        )
        rec = parse_kv_payload(payload)
        self.assertEqual(rec["our_composition"], {"MARINE": 32})
        self.assertEqual(rec["enemy_composition"], {"ZEALOT": 7})

    def test_builds_encounter_windows_from_start_and_end(self) -> None:
        text = """
07:02 ENC_EVT encounter_id='enc:000004' event_type='encounter_started' game_time=422.14 our_composition={'MARINE': 39}
07:31 ENC_EVT efficiency=0.663 encounter_id='enc:000004' enemy_resources_destroyed=1475 event_type='encounter_ended' game_time=451.25 our_resources_lost=2225 our_units_lost={'MARINE': 28}
"""
        encounters = parse_encounters(text)
        self.assertEqual(len(encounters), 1)
        self.assertEqual(encounters[0]["encounter_id"], "enc:000004")
        self.assertAlmostEqual(encounters[0]["start"], 422.14)
        self.assertAlmostEqual(encounters[0]["end"], 451.25)

    def test_reads_objective_positions_from_move_evt(self) -> None:
        text = "06:40 MOVE_EVT event='attack_power_snapshot' game_time=400.0 target=(93.0, 143.0)\n"
        objectives = parse_objectives(text)
        self.assertEqual(len(objectives), 1)
        self.assertAlmostEqual(objectives[0]["time"], 400.0)
        self.assertEqual(objectives[0]["x"], 93.0)
        self.assertEqual(objectives[0]["y"], 143.0)

    def test_reads_encounter_location_when_move_evt_is_absent(self) -> None:
        text = "06:40 ENC_EVT encounter_id='enc:000001' event_type='encounter_started' game_time=400.0 location=[80.0, 120.0]\n"
        self.assertEqual(parse_objectives(text), [])
        objectives = parse_enc_objectives(text)
        self.assertEqual(len(objectives), 1)
        self.assertEqual(objectives[0]["source"], "enc_location")
        self.assertEqual(objectives[0]["x"], 80.0)
        self.assertEqual(objectives[0]["y"], 120.0)


if __name__ == "__main__":
    unittest.main()
