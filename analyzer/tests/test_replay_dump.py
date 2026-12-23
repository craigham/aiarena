import json
import subprocess
import unittest
from pathlib import Path


REPO = Path(__file__).resolve().parents[2]
DUMP = REPO / "analyzer" / "dump_replay.mjs"
SAMPLE = REPO / "replay" / "test" / "test.SC2Replay"


class ReplayDumpTest(unittest.TestCase):
    def test_dump_includes_unit_positions_from_tracker(self) -> None:
        result = subprocess.run(
            ["node", str(DUMP), str(SAMPLE)],
            check=True,
            capture_output=True,
            text=True,
            cwd=str(REPO / "replay"),
        )
        payload = json.loads(result.stdout)
        self.assertGreater(len(payload["positions"]), 0)
        sample = payload["positions"][0]
        self.assertIn("tag", sample)
        self.assertIn("x", sample)
        self.assertIn("y", sample)
        self.assertIn("time", sample)


if __name__ == "__main__":
    unittest.main()
