# SPDX-License-Identifier: AGPL-3.0-or-later
"""python -I tools/test_roadway_stops.py: which roadway stops tools/roadway_stops.py asks about (#894)."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from roadway_stops import NO_KERB, ask  # noqa: E402


class Ask(unittest.TestCase):
    def test_a_lane_beside_the_track_and_one_past_a_platform(self):
        self.assertIsNone(ask(True, 4.5, 3.3))            # (Čechův most A: the lane's own line)
        self.assertIsNone(ask(True, 4.2, None))           # (Lipanská A: the cars drive on the track)
        self.assertIn("past a platform", ask(True, 11.8, 5.6))  # (Želivského O)
        self.assertIn("no kerb", ask(True, NO_KERB, None))      # (Štvanice A)
        self.assertIsNone(ask(True, NO_KERB, 3.4))

    def test_a_platform_and_a_lane_the_survey_misses(self):
        self.assertIsNone(ask(False, None, None))
        self.assertIsNone(ask(False, None, 4.4))          # (an island, the road past it: Ohrada B)
        self.assertIn("beside the track", ask(False, None, 3.5))  # (Holešovická tržnice A)


if __name__ == "__main__":
    unittest.main()
