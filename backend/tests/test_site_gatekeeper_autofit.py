from __future__ import annotations

import os
import unittest

os.environ.pop("LLM_PROVIDER", None)

from backend.agent import run_agent
from backend.site_checker import check_site_fit


class SiteGatekeeperAutofitTests(unittest.TestCase):
    def test_invalid_rotation_proposes_autofit_and_preserves_current_geometry(self) -> None:
        initial = run_agent("Build a 2-storey building on a 30x10m site", None)
        before = initial["state"]

        result = run_agent("rotate the building 45", before)
        state = result["state"]
        pending = state["backend"]["semantic_memory"]["pending_autofit"]

        self.assertEqual(result["action"], "site_autofit_proposal")
        self.assertEqual(state["building"]["footprint"], before["building"]["footprint"])
        self.assertIn("Say 'apply it' to continue", result["message"])
        self.assertFalse(state["reasoning"]["evaluation"]["site_check"]["fits_inside_site"])
        self.assertTrue(state["reasoning"]["evaluation"]["autofit_proposal"]["available"])
        self.assertEqual(pending["action"], "rotate")
        self.assertLess(abs(pending["autofit"]["fitted_delta_degrees"]), 45)
        self.assertTrue(
            check_site_fit(
                pending["candidate_state"]["building"]["footprint"],
                pending["candidate_state"]["site"]["boundary"],
            )["fits_inside_site"]
        )

    def test_apply_autofit_confirmation_applies_pending_candidate(self) -> None:
        initial = run_agent("Build a 2-storey building on a 30x10m site", None)
        proposal = run_agent("rotate the building 45", initial["state"])
        pending = proposal["state"]["backend"]["semantic_memory"]["pending_autofit"]

        result = run_agent("apply it", proposal["state"])
        state = result["state"]

        self.assertEqual(result["action"], "apply_autofit")
        self.assertEqual(
            state["building"]["footprint"],
            pending["candidate_state"]["building"]["footprint"],
        )
        self.assertNotIn("pending_autofit", state["backend"]["semantic_memory"])
        self.assertTrue(
            state["reasoning"]["evaluation"]["site_check"]["fits_inside_site"]
        )

    def test_cancel_autofit_confirmation_preserves_current_geometry(self) -> None:
        initial = run_agent("Build a 2-storey building on a 30x10m site", None)
        proposal = run_agent("rotate the building 45", initial["state"])

        result = run_agent("cancel", proposal["state"])
        state = result["state"]

        self.assertEqual(result["action"], "cancel_autofit")
        self.assertEqual(
            state["building"]["footprint"],
            initial["state"]["building"]["footprint"],
        )
        self.assertNotIn("pending_autofit", state["backend"]["semantic_memory"])

    def test_invalid_area_growth_proposes_smaller_fitted_area(self) -> None:
        initial = run_agent("Build a 2-storey building on a 10x10m site", None)

        result = run_agent("Increase the area by 1000%", initial["state"])
        state = result["state"]
        pending = state["backend"]["semantic_memory"]["pending_autofit"]

        self.assertEqual(result["action"], "site_autofit_proposal")
        self.assertEqual(
            state["building"]["footprint"],
            initial["state"]["building"]["footprint"],
        )
        self.assertEqual(pending["action"], "adjust_area_proportion")
        self.assertLess(
            pending["candidate_state"]["metrics"]["footprintArea"],
            pending["requested_state"]["metrics"]["footprintArea"],
        )
        self.assertTrue(pending["site_check"]["fits_inside_site"])


if __name__ == "__main__":
    unittest.main()
