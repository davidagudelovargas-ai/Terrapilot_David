from __future__ import annotations

import os
import unittest

os.environ.pop("LLM_PROVIDER", None)

from backend.agent import run_agent


class FloorChangeMessageTests(unittest.TestCase):
    def test_gfa_message_uses_decreased_when_floor_count_goes_down(self) -> None:
        initial = run_agent("Build a 2-storey French house on a 10x10m site", None)
        three = run_agent("make 3 floors", initial["state"])
        one = run_agent("make 1 floor", three["state"])

        self.assertIn("GFA decreased", one["message"])
        self.assertNotIn("GFA increased from 91.2 sqm to 30.4 sqm", one["message"])


if __name__ == "__main__":
    unittest.main()
