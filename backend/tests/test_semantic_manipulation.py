from __future__ import annotations

import os
import unittest

os.environ.pop("LLM_PROVIDER", None)

from backend.agent import run_agent
from backend.parser import parse_prompt


class SemanticManipulationParserTests(unittest.TestCase):
    def test_builds_semantic_frame_for_high_level_shape_intents(self) -> None:
        examples = [
            ("I want an east-facing patio", "courtyard_facade_orientation", "courtyard_orientation"),
            ("I want a courtyard building", "courtyard_facade_orientation", "shape_selection"),
            ("This facade is too narrow", "facade_edge_manipulation", "extend_facade"),
            ("The living room should be on the right wing", "wing_manipulation", "assign_program_to_wing"),
        ]

        for prompt, expected_family, expected_operation in examples:
            with self.subTest(prompt=prompt):
                intent = parse_prompt(prompt, None)
                operations = [operation["type"] for operation in intent["semantic_frame"]["operations"]]

                self.assertEqual(intent["command_type"], "semantic_manipulation")
                self.assertEqual(intent["intent_family"], expected_family)
                self.assertIn(expected_operation, operations)
                self.assertTrue(intent["semantic_frame"]["constraints"]["preserve_site"])

    def test_specific_semantic_targets_take_priority_over_followup_memory(self) -> None:
        current = {
            "backend": {
                "semantic_memory": {
                    "last_intent_family": "courtyard_facade_orientation",
                    "target_elements": {"facade_orientation": "north"},
                }
            }
        }

        wing_intent = parse_prompt("Make one wing bigger than the other", current)
        keep_intent = parse_prompt("Keep the previous placement but make the right wing bigger", current)
        followup_intent = parse_prompt("make it bigger", current)

        self.assertEqual(wing_intent["intent_family"], "wing_manipulation")
        self.assertEqual(wing_intent["action"], "resize_wing")
        self.assertEqual(keep_intent["intent_family"], "wing_manipulation")
        self.assertEqual(keep_intent["targets"]["wing"], "right")
        self.assertTrue(keep_intent["semantic_frame"]["constraints"]["preserve_placement"])
        self.assertEqual(followup_intent["intent_family"], "follow_up")

    def test_parses_spanish_courtyard_facade_orientation(self) -> None:
        intent = parse_prompt(
            "Quiero un patio orientado al este y una fachada larga que de a la calle norte",
            None,
        )

        self.assertEqual(intent["command_type"], "semantic_manipulation")
        self.assertEqual(intent["action"], "orient_courtyard_facade")
        self.assertEqual(intent["intent_family"], "courtyard_facade_orientation")
        self.assertEqual(intent["targets"]["courtyard_orientation"], "east")
        self.assertEqual(intent["targets"]["facade_orientation"], "north")

    def test_parses_wing_area_and_followup_families(self) -> None:
        wing_intent = parse_prompt("Haz el ala derecha mas grande", None)
        area_intent = parse_prompt("Aumenta el area en 30%", None)
        followup_intent = parse_prompt(
            "hazlo mas grande",
            {"backend": {"semantic_memory": {"last_intent_family": "wing_manipulation"}}},
        )

        self.assertEqual(wing_intent["intent_family"], "wing_manipulation")
        self.assertEqual(wing_intent["targets"]["wing"], "right")
        self.assertGreater(wing_intent["factor"], 1)
        self.assertEqual(area_intent["intent_family"], "area_proportion")
        self.assertAlmostEqual(area_intent["factor"], 1.3)
        self.assertEqual(followup_intent["intent_family"], "follow_up")
        self.assertEqual(followup_intent["follow_up_action"], "increase_previous_target")

    def test_routes_architectural_demo_prompts_to_explicit_tools(self) -> None:
        examples = [
            (
                "Generate a mid-rise office building with efficient floor plates.",
                ["set_building_program", "set_height_category"],
            ),
            (
                "Adjust the massing so the main office wings prioritize views toward the south.",
                ["prioritize_directional_views"],
            ),
            (
                "Organize the main pedestrian entrance and arrival plaza on the east side of the site.",
                ["place_access_point"],
            ),
            (
                "Reduce the building footprint but preserve the overall GFA by increasing floors if needed.",
                ["adjust_footprint_preserve_gfa"],
            ),
            (
                "Make it compact, preserve views and access, and avoid a simple bar-shaped footprint.",
                ["reselect_shape_with_constraints"],
            ),
        ]

        for prompt, expected_tools in examples:
            with self.subTest(prompt=prompt):
                intent = parse_prompt(prompt, {"backend": {"semantic_memory": {}}})
                operations = [
                    operation["type"]
                    for operation in intent["semantic_frame"]["operations"]
                ]

                self.assertEqual(intent["command_type"], "semantic_manipulation")
                for tool in expected_tools:
                    self.assertIn(tool, operations)


class SemanticManipulationAgentTests(unittest.TestCase):
    def test_high_level_patios_and_program_prompts_change_geometry(self) -> None:
        initial = run_agent("Build a 2-storey building on a 30x30m site", None)
        patio = run_agent("I want an east-facing patio", initial["state"])
        program = run_agent("The living room should be on the right wing", patio["state"])

        self.assertEqual(patio["command_type"], "semantic_manipulation")
        self.assertIn(patio["state"]["building"]["buildingType"], {"U", "O", "S"})
        self.assertGreater(len(patio["state"]["building"]["voids"]), 0)
        self.assertIn(
            "semantic_frame",
            patio["state"]["backend"]["semantic_memory"],
        )
        self.assertEqual(program["command_type"], "semantic_manipulation")
        self.assertEqual(program["state"]["reasoning"]["intent_family"], "wing_manipulation")
        self.assertIn(
            "assign_program_to_wing",
            program["state"]["reasoning"]["evaluation"]["operation_sequence"],
        )

    def test_semantic_prompt_creates_courtyard_capable_state_when_empty(self) -> None:
        result = run_agent(
            "I want an east-facing patio and a long facade facing the north street",
            None,
        )

        self.assertEqual(result["command_type"], "semantic_manipulation")
        self.assertEqual(result["action"], "orient_courtyard_facade")
        self.assertIsNotNone(result["state"])
        state = result["state"]
        self.assertIn(state["building"]["buildingType"], {"U", "O"})
        self.assertGreater(len(state["building"]["voids"]), 0)
        self.assertEqual(
            state["backend"]["semantic_memory"]["last_intent_family"],
            "courtyard_facade_orientation",
        )
        self.assertEqual(
            state["reasoning"]["evaluation"]["targets"]["facade_orientation"],
            "north",
        )

    def test_semantic_followup_uses_previous_state_instead_of_regenerating(self) -> None:
        initial = run_agent("Build a 2-storey building on a 30x30m site", None)
        oriented = run_agent(
            "Quiero un patio orientado al este y una fachada larga que de a la calle norte",
            initial["state"],
        )
        enlarged = run_agent("hazlo mas grande", oriented["state"])

        self.assertEqual(enlarged["command_type"], "semantic_manipulation")
        self.assertEqual(enlarged["action"], "semantic_follow_up")
        self.assertEqual(enlarged["state"]["site"], oriented["state"]["site"])
        self.assertEqual(
            enlarged["state"]["building"]["floors"],
            oriented["state"]["building"]["floors"],
        )
        self.assertEqual(
            enlarged["state"]["building"]["style"],
            oriented["state"]["building"]["style"],
        )
        self.assertGreater(
            enlarged["state"]["metrics"]["footprintArea"],
            oriented["state"]["metrics"]["footprintArea"],
        )
        self.assertEqual(
            enlarged["state"]["backend"]["semantic_memory"]["last_intent_family"],
            "follow_up",
        )

    def test_wing_and_area_edits_update_metrics_and_memory(self) -> None:
        initial = run_agent("Build a 2-storey building on a 30x30m site", None)
        wing_proposal = run_agent("Make the east wing bigger", initial["state"])
        wing = run_agent("apply it", wing_proposal["state"])
        area_proposal = run_agent("Increase the area by 30%", wing["state"])
        area = (
            run_agent("apply it", area_proposal["state"])
            if area_proposal["action"] == "site_autofit_proposal"
            else area_proposal
        )

        self.assertEqual(wing["state"]["backend"]["semantic_memory"]["target_elements"]["wing"], "east")
        self.assertGreater(
            wing["state"]["backend"]["wing_parameters"]["east"]["width_factor"],
            1,
        )
        self.assertEqual(area["state"]["backend"]["semantic_memory"]["last_intent_family"], "area_proportion")
        self.assertGreater(area["state"]["metrics"]["footprintArea"], wing["state"]["metrics"]["footprintArea"])

    def test_architectural_tool_router_sequence_is_auditable(self) -> None:
        current = run_agent("Generate a mid-rise office building with efficient floor plates.", None)
        prompts = [
            ("Adjust the massing so the main office wings prioritize views toward the south.", "prioritize_directional_views"),
            ("Organize the main pedestrian entrance and arrival plaza on the east side of the site.", "place_access_point"),
            ("Reduce the building footprint but preserve the overall GFA by increasing floors if needed.", "adjust_footprint_preserve_gfa"),
            ("Make it compact, preserve views and access, and avoid a simple bar-shaped footprint.", "reselect_shape_with_constraints"),
        ]

        for prompt, expected_tool in prompts:
            with self.subTest(prompt=prompt):
                current = run_agent(prompt, current["state"])
                self.assertIsNotNone(current["state"])
                self.assertNotIn("did not recognize", current["message"].lower())
                evaluation = current["state"]["reasoning"]["evaluation"]
                self.assertEqual(evaluation["selected_tool"], expected_tool)
                self.assertIn("tool_parameters", evaluation)
                self.assertIn(
                    evaluation["tool_result"]["final_result"],
                    {"applied", "auto_fitted", "alternative_selected", "blocked", "recorded"},
                )
                self.assertIn("site_fit", evaluation["tool_result"])


if __name__ == "__main__":
    unittest.main()
