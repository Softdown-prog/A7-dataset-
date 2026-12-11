import math

import unittest

from a7_dataset.volume_engine.volume_ik import flexion_degrees, solve_chain, two_link_reach


def _lengths(points):
    return [math.dist(a, b) for a, b in zip(points, points[1:])]


class VolumeIkTests(unittest.TestCase):
    def assert_close(self, actual, expected, *, rel_tol=1e-6, abs_tol=1e-12):
        """Match the original asymmetric numeric tolerance (relative to expected)."""
        if isinstance(expected, (tuple, list)):
            self.assertEqual(len(actual), len(expected))
            for index, (value, target) in enumerate(zip(actual, expected)):
                with self.subTest(index=index):
                    self.assert_close(value, target, rel_tol=rel_tol, abs_tol=abs_tol)
        else:
            self.assertTrue(math.isfinite(actual) and math.isfinite(expected)
                            and abs(actual - expected) <= max(abs_tol, rel_tol * abs(expected)),
                            f"{actual!r} != {expected!r} within original tolerance")

    def test_two_link_reaches_a_spatial_target_with_explicit_bend_plane(self):
        original = ((1, 2, 3), (2.5, 2, 3), (3.5, 2, 3))
        target = (2, 3, 4)
        toward = solve_chain(original, target, pole=(0, 3, 3))
        away = solve_chain(original, target, pole=(3, 0, 3))

        self.assertTrue(toward.converged and away.converged, "toward.converged and away.converged")
        self.assertTrue(toward.points[0] == original[0], "toward.points[0] == original[0]")
        self.assert_close(toward.points[-1], target)
        self.assertTrue(toward.points[1][1] > away.points[1][1], "toward.points[1][1] > away.points[1][1]")
        self.assert_close(_lengths(toward.points), _lengths(original))
        self.assertTrue(toward == solve_chain(original, target, pole=(0, 3, 3)), "toward == solve_chain(original, target, pole=(0, 3, 3))")

    def test_two_link_projects_outside_targets_to_the_reach_boundary(self):
        for target, expected_endpoint, angle in [((9, 0, 0), (3, 0, 0), 0), ((0.2, 0, 0), (1, 0, 0), 180)]:
            with self.subTest(target=target, expected_endpoint=expected_endpoint, angle=angle):
                original = ((0, 0, 0), (2, 0, 0), (3, 0, 0))
                result = solve_chain(original, target)
                self.assertTrue(not result.converged, "not result.converged")
                self.assert_close(result.points[-1], expected_endpoint)
                self.assert_close(result.target_error, math.dist(expected_endpoint, target))
                self.assert_close(flexion_degrees(*result.points), angle)
                self.assert_close(_lengths(result.points), (2, 1))

    def test_two_link_applies_angular_bounds(self):
        for goal, bound, angle in [((9, 0, 0), 1, 30), ((0, 0, 0), 0, 125)]:
            with self.subTest(goal=goal, bound=bound, angle=angle):
                original = ((0, 0, 0), (2, 0, 0), (3, 0, 0))
                limits = (30, 125)
                radii = two_link_reach((2, 1), limits)
                result = solve_chain(original, goal, pole=(0, 0, 1), limits=[limits])
                self.assert_close(math.dist(result.points[0], result.points[-1]), radii[bound])
                self.assert_close(flexion_degrees(*result.points), angle)

    def test_two_link_preserves_the_pole_for_equal_length_links_at_a_folded_target(self):
        original = ((0, 0, 0), (1, 0, 0), (2, 0, 0))
        result = solve_chain(original, (0, 0, 0), pole=(0, 0, 1))
        self.assertTrue(result.points == ((0, 0, 0), (0, 0, 1), (0, 0, 0)), "result.points == ((0, 0, 0), (0, 0, 1), (0, 0, 0))")
        self.assertTrue(result.converged, "result.converged")

    def test_fk_blend_keeps_exact_zero_and_preserves_lengths_between_endpoints(self):
        original = ((0, 0, 0), (1, 0, 0), (1, 1, 0))
        target = (0.5, 1.5, 0.5)
        off = solve_chain(original, target, blend=0)
        middle = solve_chain(original, target, pole=(0, 0, 1), blend=0.5)
        almost_off = solve_chain(original, target, pole=(0, 0, 1), blend=1e-6)
        self.assertTrue(off.points == original, "off.points == original")
        self.assert_close(middle.points[-1], (0.75, 1.25, 0.25))
        self.assert_close(_lengths(middle.points), (1, 1))
        self.assertTrue(math.dist(almost_off.points[1], original[1]) < 1e-5, "math.dist(almost_off.points[1], original[1]) < 1e-5")

    def test_fk_blend_corrects_an_out_of_limit_authored_pose_gradually(self):
        original = ((0, 0, 0), (1, 0, 0), (1, 1, 0))
        limits = [(0, 30)]
        quarter = solve_chain(original, original[-1], limits=limits, blend=0.25)
        full = solve_chain(original, original[-1], limits=limits)
        self.assert_close(flexion_degrees(*quarter.points), 75)
        self.assert_close(flexion_degrees(*full.points), 30)
        self.assert_close(_lengths(quarter.points), (1, 1))

    def test_fabrik_reaches_in_space_from_a_collinear_chain(self):
        for target in [(1.4, 0, 0), (1.2, 0.7, 0.3), (0, 0, 0)]:
            with self.subTest(target=target):
                original = ((0, 0, 0), (1, 0, 0), (2, 0, 0), (3, 0, 0), (4, 0, 0))
                result = solve_chain(original, target, pole=(0, 0, 1), iterations=64)
                self.assertTrue(result.converged, "result.converged")
                self.assertTrue(result.points[0] == original[0], "result.points[0] == original[0]")
                self.assert_close(result.points[-1], target, rel_tol=0, abs_tol=1e-6)
                self.assert_close(_lengths(result.points), (1, 1, 1, 1))
                self.assertTrue(result == solve_chain(original, target, pole=(0, 0, 1), iterations=64), "result == solve_chain(original, target, pole=(0, 0, 1), iterations=64)")

    def test_fabrik_completes_a_free_target_close_to_full_extension(self):
        original = ((0, 0, 0), (0.6, 0, 0), (1.5, 0, 0), (2.7, 0, 0))
        target = (0, 2.69999, 0)
        result = solve_chain(original, target, iterations=1, tolerance=1e-8)
        self.assertTrue(result.converged, "result.converged")
        self.assert_close(result.points[-1], target, rel_tol=0, abs_tol=1e-8)
        self.assert_close(_lengths(result.points), (0.6, 0.9, 1.2))

    def test_fabrik_keeps_flexion_bounds_when_the_target_cannot_be_reached(self):
        original = ((0, 0, 0), (1, 0, 0), (2, 0, 0), (3, 0, 0))
        limits = ((35, 45), (45, 65))
        result = solve_chain(original, (9, 0, 0), pole=(0, 0, 1), limits=limits)
        angles = [flexion_degrees(*result.points[index:index + 3]) for index in range(2)]
        self.assertTrue(not result.converged, "not result.converged")
        self.assertTrue(result.target_error > 6, "result.target_error > 6")
        self.assertTrue(35 - 1e-8 <= angles[0] <= 45 + 1e-8, "35 - 1e-8 <= angles[0] <= 45 + 1e-8")
        self.assertTrue(45 - 1e-8 <= angles[1] <= 65 + 1e-8, "45 - 1e-8 <= angles[1] <= 65 + 1e-8")
        self.assert_close(_lengths(result.points), (1, 1, 1))

    def test_fabrik_preserves_lengths_when_pole_rotates_the_solution_around_the_tip_axis(self):
        original = ((0, 0, 0), (1, 1, 0), (2, 1, 0), (3, 0, 0))
        planar = solve_chain(original, original[-1], pole=(0, -3, 0))
        upright = solve_chain(original, original[-1], pole=(0, 0, 3))
        self.assertTrue(planar.points[1][1] < 0, "planar.points[1][1] < 0")
        self.assertTrue(upright.points[1][2] > 0, "upright.points[1][2] > 0")
        for result in (planar, upright):
            self.assertTrue(result.points[-1] == original[-1], "result.points[-1] == original[-1]")
            self.assert_close(_lengths(result.points), _lengths(original))

    def test_invalid_solver_inputs_are_rejected(self):
        for options in [
                {"limits": []},
                {"limits": [(70, 20)]},
                {"limits": [(0, 181)]},
                {"blend": float("nan")},
                {"iterations": 0},
                {"tolerance": 0},
                {"pole": (1, float("inf"), 0)},
            ]:
            with self.subTest(options=options):
                with self.assertRaises(ValueError):
                    solve_chain(((0, 0, 0), (1, 0, 0), (2, 0, 0)), (0, 0, 0), **options)

    def test_zero_length_segments_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "nondegenerate"):
            solve_chain(((0, 0, 0), (1, 0, 0), (1, 0, 0)), (1, 0, 0))
