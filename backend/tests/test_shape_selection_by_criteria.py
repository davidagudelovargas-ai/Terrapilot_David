from __future__ import annotations

import os
import unittest

os.environ.pop("LLM_PROVIDER", None)

from backend.agent import run_agent
from backend.parser import parse_prompt


PROMPT = (
    "I need a compact building on a 30x30m site, but it should not feel as a simple bar. "
    "Choose a better footprint for daylight, access, and future program flexibility"
)


class ShapeSelectionByCriteriaTests(unittest.TestCase):
    def test_parser_routes_design_criteria_before_site_resize(self) -> None:
        intent = parse_prompt(PROMPT, None)

        self.assertEqual(intent["command_type"], "semantic_manipulation")
        self.assertEqual(intent["action"], "select_shape_by_criteria")
        self.assertEqual(intent["intent_family"], "shape_selection_by_criteria")
        self.assertEqual(intent["targets"]["site_width"], 30.0)
        self.assertEqual(intent["targets"]["site_depth"], 30.0)
        self.assertEqual(intent["targets"]["avoid_shape"], "I")
        self.assertIn("daylight", intent["targets"]["criteria"])
        self.assertIn("access", intent["targets"]["criteria"])
        self.assertIn("program_flexibility", intent["targets"]["criteria"])
        self.assertEqual(
            intent["semantic_frame"]["operations"][0]["type"],
            "evaluate_candidate_shapes",
        )

    def test_agent_creates_non_bar_design_from_empty_state(self) -> None:
        result = run_agent(PROMPT, None)

        self.assertEqual(result["command_type"], "semantic_manipulation")
        self.assertEqual(result["action"], "select_shape_by_criteria")
        self.assertIsNotNone(result["state"])
        state = result["state"]
        self.assertEqual(state["site"]["width"], 30.0)
        self.assertEqual(state["site"]["depth"], 30.0)
        self.assertNotEqual(state["building"]["buildingType"], "I")
        self.assertEqual(
            state["reasoning"]["intent_family"],
            "shape_selection_by_criteria",
        )
        self.assertIn(
            "evaluate_candidate_shapes",
            state["reasoning"]["evaluation"]["operation_sequence"],
        )


if __name__ == "__main__":
    unittest.main()
