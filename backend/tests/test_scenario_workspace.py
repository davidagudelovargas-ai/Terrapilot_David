from __future__ import annotations

import os
import unittest

from fastapi.testclient import TestClient

os.environ.pop("LLM_PROVIDER", None)

from backend.main import app


SITE_GEOJSON = {
    "type": "Feature",
    "properties": {},
    "geometry": {
        "type": "Polygon",
        "coordinates": [[
            [-74.0000, 4.0000],
            [-73.9997, 4.0000],
            [-73.9997, 4.0003],
            [-74.0000, 4.0003],
            [-74.0000, 4.0000],
        ]],
    },
}


class ScenarioWorkspaceTests(unittest.TestCase):
    def test_initial_prompt_with_drawn_site_returns_three_valid_scenarios(self) -> None:
        client = TestClient(app)

        response = client.post(
            "/api/agent/scenarios",
            json={
                "prompt": "I need a compact building with daylight and open space",
                "site_geojson": SITE_GEOJSON,
            },
        )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(len(payload["scenarios"]), 3)
        self.assertEqual(payload["source_prompt"], "I need a compact building with daylight and open space")
        self.assertEqual(payload["site_geojson"], SITE_GEOJSON)
        self.assertEqual(payload["active_scenario_id"], payload["scenarios"][0]["scenario_id"])
        for scenario in payload["scenarios"]:
            self.assertIn(scenario["strategy"], {"balanced", "open_space", "compact"})
            self.assertGreaterEqual(scenario["score"], 0)
            self.assertLessEqual(scenario["score"], 1)
            self.assertEqual(scenario["status"], "initial")
            self.assertIsNotNone(scenario["state"])
            self.assertGreater(len(scenario["state"]["building"]["footprint"]), 2)
            self.assertGreater(scenario["state"]["metrics"]["gfa"], 0)

    def test_missing_drawn_site_does_not_generate_scenarios(self) -> None:
        client = TestClient(app)

        response = client.post(
            "/api/agent/scenarios",
            json={"prompt": "Generate options"},
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("Draw a site boundary first", response.json()["detail"])

    def test_mid_rise_office_scenario_prompt_generates_options(self) -> None:
        client = TestClient(app)

        response = client.post(
            "/api/agent/scenarios",
            json={
                "prompt": (
                    "Using the current drawn Mapbox boundary, generate a mid-rise "
                    "office building with efficient floor plates, good daylight, "
                    "and a clear open space strategy."
                ),
                "site_geojson": SITE_GEOJSON,
            },
        )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(len(payload["scenarios"]), 3)
        self.assertTrue(payload["active_scenario_id"])

    def test_selected_scenario_chat_returns_one_derived_scenario(self) -> None:
        client = TestClient(app)
        collection = client.post(
            "/api/agent/scenarios",
            json={
                "prompt": "I need a compact building with daylight and open space",
                "site_geojson": SITE_GEOJSON,
            },
        ).json()
        selected = collection["scenarios"][0]

        response = client.post(
            "/api/agent/chat",
            json={
                "prompt": "Make the east wing bigger",
                "state": selected["state"],
                "parent_scenario_id": selected["scenario_id"],
            },
        )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertIn("derived_scenario", payload)
        derived = payload["derived_scenario"]
        self.assertEqual(derived["parent_scenario_id"], selected["scenario_id"])
        self.assertEqual(derived["status"], "derived")
        self.assertEqual(derived["iteration_index"], selected["state"]["iteration"] + 1)
        self.assertIsNotNone(derived["state"])
        self.assertEqual(derived["state"]["site"], selected["state"]["site"])

    def test_selected_scenario_demo_refinement_prompts_preserve_chat_contract(self) -> None:
        client = TestClient(app)
        collection = client.post(
            "/api/agent/scenarios",
            json={
                "prompt": (
                    "Using the current drawn Mapbox boundary, generate a compact "
                    "building that preserves open space, maximizes daylight, and "
                    "avoids a simple bar shape."
                ),
                "site_geojson": SITE_GEOJSON,
            },
        ).json()
        selected = collection["scenarios"][0]

        for prompt in (
            "Make the building more compact while keeping the same general orientation and open space strategy.",
            "Increase the usable area by 20%, but preserve the current site fit and courtyard logic.",
        ):
            with self.subTest(prompt=prompt):
                response = client.post(
                    "/api/agent/chat",
                    json={
                        "prompt": prompt,
                        "state": selected["state"],
                        "parent_scenario_id": selected["scenario_id"],
                    },
                )

                self.assertEqual(response.status_code, 200)
                payload = response.json()
                self.assertIsNotNone(payload.get("state"))
                self.assertIn("derived_scenario", payload)
                self.assertEqual(
                    payload["derived_scenario"]["parent_scenario_id"],
                    selected["scenario_id"],
                )


if __name__ == "__main__":
    unittest.main()
