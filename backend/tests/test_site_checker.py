from __future__ import annotations

import unittest

from backend.site_checker import check_site_fit


class SiteCheckerTests(unittest.TestCase):
    def test_rectangle_footprint_inside_rectangle_site_passes(self) -> None:
        result = check_site_fit(
            footprint=[
                {"x": -4, "y": -4},
                {"x": 4, "y": -4},
                {"x": 4, "y": 4},
                {"x": -4, "y": 4},
            ],
            site_boundary=[
                {"x": -10, "y": -10},
                {"x": 10, "y": -10},
                {"x": 10, "y": 10},
                {"x": -10, "y": 10},
            ],
        )

        self.assertTrue(result["fits_inside_site"])
        self.assertEqual(result["outside_vertex_count"], 0)
        self.assertEqual(result["edge_crossing_count"], 0)

    def test_l_shaped_site_rejects_footprint_inside_bbox_but_outside_polygon(self) -> None:
        result = check_site_fit(
            footprint=[
                {"x": 2, "y": 2},
                {"x": 8, "y": 2},
                {"x": 8, "y": 8},
                {"x": 2, "y": 8},
            ],
            site_boundary=[
                {"x": -10, "y": -10},
                {"x": 10, "y": -10},
                {"x": 10, "y": 0},
                {"x": 0, "y": 0},
                {"x": 0, "y": 10},
                {"x": -10, "y": 10},
            ],
        )

        self.assertFalse(result["fits_inside_site"])
        self.assertGreater(result["outside_vertex_count"], 0)

    def test_boundary_touching_points_pass_with_tolerance(self) -> None:
        result = check_site_fit(
            footprint=[
                {"x": -10.005, "y": -4},
                {"x": 4, "y": -4},
                {"x": 4, "y": 4},
                {"x": -10.005, "y": 4},
            ],
            site_boundary=[
                {"x": -10, "y": -10},
                {"x": 10, "y": -10},
                {"x": 10, "y": 10},
                {"x": -10, "y": 10},
            ],
            tolerance_m=0.01,
        )

        self.assertTrue(result["fits_inside_site"])

    def test_edge_crossing_fails_even_when_vertices_are_inside(self) -> None:
        result = check_site_fit(
            footprint=[
                {"x": -8, "y": -8},
                {"x": 8, "y": -8},
                {"x": -8, "y": 8},
                {"x": 8, "y": 8},
            ],
            site_boundary=[
                {"x": -10, "y": -10},
                {"x": 10, "y": -10},
                {"x": 10, "y": 10},
                {"x": -10, "y": 10},
            ],
        )

        self.assertFalse(result["fits_inside_site"])
        self.assertGreater(result["edge_crossing_count"], 0)


if __name__ == "__main__":
    unittest.main()
