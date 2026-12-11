import math

import pytest

from a7_dataset.volume_engine.volume_ik import flexion_degrees, solve_chain, two_link_reach


def _lengths(points):
    return [math.dist(a, b) for a, b in zip(points, points[1:])]


def test_two_link_reaches_a_spatial_target_with_explicit_bend_plane():
    original = ((1, 2, 3), (2.5, 2, 3), (3.5, 2, 3))
    target = (2, 3, 4)
    toward = solve_chain(original, target, pole=(0, 3, 3))
    away = solve_chain(original, target, pole=(3, 0, 3))

    assert toward.converged and away.converged
    assert toward.points[0] == original[0]
    assert toward.points[-1] == pytest.approx(target)
    assert toward.points[1][1] > away.points[1][1]
    assert _lengths(toward.points) == pytest.approx(_lengths(original))
    assert toward == solve_chain(original, target, pole=(0, 3, 3))


@pytest.mark.parametrize(
    ("target", "expected_endpoint", "angle"),
    [((9, 0, 0), (3, 0, 0), 0), ((0.2, 0, 0), (1, 0, 0), 180)],
)
def test_two_link_projects_outside_targets_to_the_reach_boundary(target, expected_endpoint, angle):
    original = ((0, 0, 0), (2, 0, 0), (3, 0, 0))
    result = solve_chain(original, target)
    assert not result.converged
    assert result.points[-1] == pytest.approx(expected_endpoint)
    assert result.target_error == pytest.approx(math.dist(expected_endpoint, target))
    assert flexion_degrees(*result.points) == pytest.approx(angle)
    assert _lengths(result.points) == pytest.approx((2, 1))


@pytest.mark.parametrize(("goal", "bound", "angle"), [((9, 0, 0), 1, 30), ((0, 0, 0), 0, 125)])
def test_two_link_applies_angular_bounds(goal, bound, angle):
    original = ((0, 0, 0), (2, 0, 0), (3, 0, 0))
    limits = (30, 125)
    radii = two_link_reach((2, 1), limits)
    result = solve_chain(original, goal, pole=(0, 0, 1), limits=[limits])
    assert math.dist(result.points[0], result.points[-1]) == pytest.approx(radii[bound])
    assert flexion_degrees(*result.points) == pytest.approx(angle)


def test_two_link_preserves_the_pole_for_equal_length_links_at_a_folded_target():
    original = ((0, 0, 0), (1, 0, 0), (2, 0, 0))
    result = solve_chain(original, (0, 0, 0), pole=(0, 0, 1))
    assert result.points == ((0, 0, 0), (0, 0, 1), (0, 0, 0))
    assert result.converged


def test_fk_blend_keeps_exact_zero_and_preserves_lengths_between_endpoints():
    original = ((0, 0, 0), (1, 0, 0), (1, 1, 0))
    target = (0.5, 1.5, 0.5)
    off = solve_chain(original, target, blend=0)
    middle = solve_chain(original, target, pole=(0, 0, 1), blend=0.5)
    almost_off = solve_chain(original, target, pole=(0, 0, 1), blend=1e-6)
    assert off.points == original
    assert middle.points[-1] == pytest.approx((0.75, 1.25, 0.25))
    assert _lengths(middle.points) == pytest.approx((1, 1))
    assert math.dist(almost_off.points[1], original[1]) < 1e-5


def test_fk_blend_corrects_an_out_of_limit_authored_pose_gradually():
    original = ((0, 0, 0), (1, 0, 0), (1, 1, 0))
    limits = [(0, 30)]
    quarter = solve_chain(original, original[-1], limits=limits, blend=0.25)
    full = solve_chain(original, original[-1], limits=limits)
    assert flexion_degrees(*quarter.points) == pytest.approx(75)
    assert flexion_degrees(*full.points) == pytest.approx(30)
    assert _lengths(quarter.points) == pytest.approx((1, 1))


@pytest.mark.parametrize("target", [(1.4, 0, 0), (1.2, 0.7, 0.3), (0, 0, 0)])
def test_fabrik_reaches_in_space_from_a_collinear_chain(target):
    original = ((0, 0, 0), (1, 0, 0), (2, 0, 0), (3, 0, 0), (4, 0, 0))
    result = solve_chain(original, target, pole=(0, 0, 1), iterations=64)
    assert result.converged
    assert result.points[0] == original[0]
    assert result.points[-1] == pytest.approx(target, abs=1e-6)
    assert _lengths(result.points) == pytest.approx((1, 1, 1, 1))
    assert result == solve_chain(original, target, pole=(0, 0, 1), iterations=64)


def test_fabrik_completes_a_free_target_close_to_full_extension():
    original = ((0, 0, 0), (0.6, 0, 0), (1.5, 0, 0), (2.7, 0, 0))
    target = (0, 2.69999, 0)
    result = solve_chain(original, target, iterations=1, tolerance=1e-8)
    assert result.converged
    assert result.points[-1] == pytest.approx(target, abs=1e-8)
    assert _lengths(result.points) == pytest.approx((0.6, 0.9, 1.2))


def test_fabrik_keeps_flexion_bounds_when_the_target_cannot_be_reached():
    original = ((0, 0, 0), (1, 0, 0), (2, 0, 0), (3, 0, 0))
    limits = ((35, 45), (45, 65))
    result = solve_chain(original, (9, 0, 0), pole=(0, 0, 1), limits=limits)
    angles = [flexion_degrees(*result.points[index:index + 3]) for index in range(2)]
    assert not result.converged
    assert result.target_error > 6
    assert 35 - 1e-8 <= angles[0] <= 45 + 1e-8
    assert 45 - 1e-8 <= angles[1] <= 65 + 1e-8
    assert _lengths(result.points) == pytest.approx((1, 1, 1))


def test_fabrik_preserves_lengths_when_pole_rotates_the_solution_around_the_tip_axis():
    original = ((0, 0, 0), (1, 1, 0), (2, 1, 0), (3, 0, 0))
    planar = solve_chain(original, original[-1], pole=(0, -3, 0))
    upright = solve_chain(original, original[-1], pole=(0, 0, 3))
    assert planar.points[1][1] < 0
    assert upright.points[1][2] > 0
    for result in (planar, upright):
        assert result.points[-1] == original[-1]
        assert _lengths(result.points) == pytest.approx(_lengths(original))


@pytest.mark.parametrize(
    "options",
    [
        {"limits": []},
        {"limits": [(70, 20)]},
        {"limits": [(0, 181)]},
        {"blend": float("nan")},
        {"iterations": 0},
        {"tolerance": 0},
        {"pole": (1, float("inf"), 0)},
    ],
)
def test_invalid_solver_inputs_are_rejected(options):
    with pytest.raises(ValueError):
        solve_chain(((0, 0, 0), (1, 0, 0), (2, 0, 0)), (0, 0, 0), **options)


def test_zero_length_segments_are_rejected():
    with pytest.raises(ValueError, match="nondegenerate"):
        solve_chain(((0, 0, 0), (1, 0, 0), (1, 0, 0)), (1, 0, 0))
