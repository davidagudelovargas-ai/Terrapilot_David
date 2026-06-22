from __future__ import annotations

import os
import unittest

os.environ.pop("LLM_PROVIDER", None)

from backend.agent import run_agent
from backend.parser import parse_prompt


def _fits_inside_site(state: dict) -> bool:
    footprint = state["building"]["footprint"]
    site = state["site"]["boundary"]
    min_x = min(point["x"] for point in footprint)
    max_x = max(point["x"] for point in footprint)
    min_y = min(point["y"] for point in footprint)
    max_y = max(point["y"] for point in footprint)
    site_min_x = min(point["x"] for point in site)
    site_max_x = max(point["x"] for point in site)
    site_min_y = min(point["y"] for point in site)
    site_max_y = max(point["y"] for point in site)
    return (
        min_x >= site_min_x
        and max_x <= site_max_x
        and min_y >= site_min_y
        and max_y <= site_max_y
    )


class ShapeChangePromptTests(unittest.TestCase):
    def test_parses_natural_shape_change_prompts(self) -> None:
        examples = {
            "Change the building to an L shape": "L",
            "Make the plan H-shaped": "H",
            "Change to a courtyard shape": "O",
        }

        for prompt, expected_type in examples.items():
            with self.subTest(prompt=prompt):
                intent = parse_prompt(prompt, {"backend": {"building_type": "I"}})
                self.assertEqual(intent["command_type"], "building")
                self.assertEqual(intent["action"], "change_shape")
                self.assertEqual(intent["building_type"], expected_type)

    def test_shape_changes_fit_inside_current_site(self) -> None:
        initial = run_agent("Build a 2-storey building on a 30x30m site", None)
        prompts = [
            "Change the building to an L shape",
            "Make the plan H-shaped",
            "Change to a courtyard shape",
        ]

        for prompt in prompts:
            with self.subTest(prompt=prompt):
                result = run_agent(prompt, initial["state"])
                self.assertEqual(result["action"], "change_shape")
                self.assertTrue(_fits_inside_site(result["state"]))


if __name__ == "__main__":
    unittest.main()
