from __future__ import annotations

import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

os.environ.pop("LLM_PROVIDER", None)

from backend.agent import build_agent_graph, run_agent, run_scenarios
from backend.main import app
from backend.tests.test_scenario_workspace import SITE_GEOJSON


class LangGraphAgentLoopTests(unittest.TestCase):
    def test_build_agent_graph_exposes_langgraph_invoke(self) -> None:
        graph = build_agent_graph()

        self.assertTrue(hasattr(graph, "invoke"))

    def test_courtyard_scenario_uses_loop_and_selects_courtyard_candidate(self) -> None:
        prompt = (
            "Generate a mixed-use building with public access on the most visible edge, "
            "private residential wings, and a protected internal courtyard."
        )

        payload = run_scenarios(prompt, SITE_GEOJSON, {"source": "test"})
        active = next(
            scenario
            for scenario in payload["scenarios"]
            if scenario["scenario_id"] == payload["active_scenario_id"]
        )
        loop = active["state"]["reasoning"]["evaluation"]["agent_loop"]

        self.assertEqual(len(payload["scenarios"]), 3)
        self.assertEqual(loop["reason_source"], "fallback")
        self.assertGreaterEqual(loop["iterations"], 1)
        self.assertGreaterEqual(loop["candidate_count"], 3)
        self.assertIn("reason_node", loop["graph_trace"])
        self.assertIn("plan_node", loop["graph_trace"])
        self.assertIn("tool_node", loop["graph_trace"])
        self.assertIn("evaluate_node", loop["graph_trace"])
        self.assertIn("commit_node", loop["graph_trace"])
        self.assertEqual(loop["final_route"], "commit")
        self.assertTrue(active["state"]["building"]["voids"])

    def test_linear_bar_prompt_does_not_select_h_or_courtyard(self) -> None:
        payload = run_scenarios(
            "Generate a linear office bar with clear street frontage and no courtyard.",
            SITE_GEOJSON,
            {"source": "test"},
        )
        active = next(
            scenario
            for scenario in payload["scenarios"]
            if scenario["scenario_id"] == payload["active_scenario_id"]
        )

        self.assertIn(active["state"]["building"]["buildingType"], {"I", "T"})
        self.assertFalse(active["state"]["building"]["voids"])

    def test_replan_node_runs_when_initial_candidates_miss_courtyard(self) -> None:
        payload = run_scenarios(
            "Generate a protected internal courtyard for residents.",
            SITE_GEOJSON,
            {"source": "test"},
        )
        active = next(
            scenario
            for scenario in payload["scenarios"]
            if scenario["scenario_id"] == payload["active_scenario_id"]
        )
        loop = active["state"]["reasoning"]["evaluation"]["agent_loop"]

        self.assertIn("replan_node", loop["graph_trace"])
        self.assertGreaterEqual(loop["iterations"], 2)
        self.assertTrue(active["state"]["building"]["voids"])

    def test_scenario_scores_site_check_and_active_selection_are_aligned(self) -> None:
        payload = run_scenarios(
            (
                "From the drawn Mapbox boundary, propose a cultural center with a "
                "generous public plaza, a long civic facade, and secondary wings "
                "for workshops and classrooms."
            ),
            SITE_GEOJSON,
            {"source": "test"},
        )

        best_score = max(scenario["score"] for scenario in payload["scenarios"])
        active = next(
            scenario
            for scenario in payload["scenarios"]
            if scenario["scenario_id"] == payload["active_scenario_id"]
        )

        self.assertGreater(best_score, 0)
        self.assertEqual(active["score"], best_score)
        for scenario in payload["scenarios"]:
            evaluation = scenario["state"]["reasoning"]["evaluation"]
            site_check = evaluation["site_check"]
            loop = evaluation["agent_loop"]
            selected = next(
                candidate
                for candidate in loop["candidate_scores"]
                if candidate["candidate_id"] == loop["selected_candidate_id"]
            )

            self.assertGreater(scenario["score"], 0)
            self.assertEqual(scenario["score"], evaluation["overall_score"])
            self.assertEqual(scenario["score"], selected["score"])
            self.assertIn("fits_inside_site", site_check)
            self.assertIn("message", site_check)

    def test_semantic_chat_derived_scenario_preserves_frontend_contract(self) -> None:
        client = TestClient(app)
        collection = client.post(
            "/api/agent/scenarios",
            json={
                "prompt": "Generate a compact building with daylight and access.",
                "site_geojson": SITE_GEOJSON,
            },
        ).json()
        selected = collection["scenarios"][0]

        response = client.post(
            "/api/agent/chat",
            json={
                "prompt": "I want an east-facing patio.",
                "state": selected["state"],
                "parent_scenario_id": selected["scenario_id"],
            },
        )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertIn("derived_scenario", payload)
        self.assertEqual(payload["derived_scenario"]["parent_scenario_id"], selected["scenario_id"])
        loop = payload["state"]["reasoning"]["evaluation"]["agent_loop"]
        self.assertEqual(loop["final_route"], "commit")
        self.assertTrue(payload["state"]["building"]["voids"])

    def test_llm_reason_source_is_preserved_in_agent_loop(self) -> None:
        llm_frame = {
            "intent_family": "shape_reselection",
            "design_goals": ["daylight", "access"],
            "avoid": ["rigid"],
            "candidate_shapes": [
                {"shape": "O", "reason": "courtyard daylight"},
                {"shape": "U", "reason": "open edge"},
            ],
            "selected_operations": [
                {"type": "shape_reselection", "target_shape": "O", "reason": "criteria_fit"}
            ],
            "evaluation_criteria": ["daylight", "access"],
            "llm_trace": {
                "provider": "cloudflare",
                "model": "@cf/test",
                "called": True,
                "valid_json": True,
                "retry_count": 0,
            },
        }

        with patch.dict("os.environ", {}, clear=True):
            initial = run_agent("Build a 2-storey building on a 30x30m site", None)
        with patch.dict("os.environ", {"LLM_PROVIDER": "cloudflare"}, clear=True), patch(
            "backend.semantic.request_semantic_frame",
            return_value=llm_frame,
        ):
            result = run_agent(
                "This L shape feels too rigid. Adjust it into a more flexible footprint.",
                initial["state"],
            )

        loop = result["state"]["reasoning"]["evaluation"]["agent_loop"]
        self.assertEqual(loop["reason_source"], "llm")
        self.assertEqual(
            result["state"]["reasoning"]["evaluation"]["llm_trace"]["provider"],
            "cloudflare",
        )


if __name__ == "__main__":
    unittest.main()
