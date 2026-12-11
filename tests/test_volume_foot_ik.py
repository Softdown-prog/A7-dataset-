"""Foot plants keep a stable ground-space target and blend support deterministically."""
import math
from pathlib import Path
import runpy
import unittest

from a7_dataset.volume_engine.volume_air_phase import validate_air_phases
from a7_dataset.volume_engine.volume_foot_ik import air_contact_ranges, prepare_foot_ik, validate_foot_ik
from a7_dataset.volume_engine.volume_geometry import rotate_xyz, subtract
from a7_dataset.volume_engine.volume_rig import Joint, Rig


class FootIKTests(unittest.TestCase):
    def setUp(self):
        joints = [Joint("pelvis", (0, 0, 2.5))]
        self.chains = {}
        self.triangles = []
        bindings = {}
        for side, x in (("left", -1), ("right", 1)):
            hip, knee, ankle = (name + "_" + side for name in ("hip", "knee", "ankle"))
            part = "sole_" + side
            joints.extend((Joint(hip, (x, 0, 2.5), "pelvis"),
                           Joint(knee, (x, 0, 1.5), hip),
                           Joint(ankle, (x, 0, .5), knee)))
            self.chains[side] = (hip, knee, ankle)
            bindings[part] = ankle
            self.triangles.append((part, "leather", ((x, -.2, 0), (x + .2, -.2, 0),
                                                   (x, .4, 0))))
        self.rig = Rig(joints, bindings)
        self.ground = list(bindings)
        self.bind = {joint.name: joint.pivot for joint in joints}
        self.reach = {side: (0, 2) for side in self.chains}

    def contact(self, side, start=0, end=1, anchor=.5, blend=.125, **extra):
        return dict(chain=side, part="sole_" + side, start=start, end=end,
                    anchor=anchor, blend=blend, **extra)

    def plan(self, spec, joint_sampler=None, *, loop=True):
        validate_foot_ik(spec, self.ground, self.rig, self.chains, loop=loop)
        return prepare_foot_ik(spec, self.triangles, self.rig, self.chains,
                               joint_sampler or (lambda time: self.bind))

    def test_uses_all_rigid_ground_geometry_of_contacting_ankle(self):
        bindings = {**self.rig.bindings, "heel": "ankle_left"}
        rig = Rig(self.rig.joints.values(), bindings)
        ground = self.ground + ["heel"]
        extra = [("heel", "leather", ((-1, 0, -.08), (-.9, 0, -.08), (-1, .1, -.03)))]
        spec = {"contacts": [self.contact("left")]}
        validate_foot_ik(spec, ground, rig, self.chains, loop=True)
        plan = prepare_foot_ik(spec, self.triangles + extra, rig, self.chains,
                               lambda time: self.bind, ground=ground)
        target = plan.sample(.5, self.bind, (0, 0, 0), self.reach).targets["left"]
        self.assertAlmostEqual(target.position[2], .58)

    def test_dual_support_anchors_to_sole_with_independent_orientation(self):
        def sample(time):
            return {**self.bind, "ankle_left": (-1, time, .8),
                    "ankle_right": (1, -time, .3)}

        angles = (20, 0, 35)
        plan = self.plan({"contacts": [self.contact("left", anchor=.25, orientation=list(angles)),
                                      self.contact("right", anchor=.75)]}, sample)
        first = plan.sample(.375, sample(.375), (0, 0, -.1), self.reach)
        second = plan.sample(.625, sample(.625), (0, 0, .1), self.reach)
        self.assertEqual(first.targets, second.targets)
        self.assertEqual(set(first.targets), {"left", "right"})
        for index, side in enumerate(("left", "right")):
            target = first.targets[side]
            self.assertEqual(target.blend, 1)
            self.assertEqual(target.load_fraction, .5)
            bind_ankle = self.bind["ankle_" + side]
            points = [rotate_xyz(subtract(p, bind_ankle), target.orientation)
                      for p in self.triangles[index][2]]
            self.assertAlmostEqual(min(p[2] + target.position[2] for p in points), 0)
        self.assertEqual(first.targets["left"].position[:2], (-1, .25))
        self.assertEqual(first.targets["right"].position[:2], (1, -.75))
        self.assertEqual(first.targets["left"].orientation, angles)

    def test_load_transfers_and_pelvis_shift_is_limited(self):
        left = self.contact("left", end=.75, anchor=.25)
        right = self.contact("right", start=.25, anchor=.75, load=.5)
        plan = self.plan({"contacts": [right, left], "maxPelvisShift": .4})
        samples = [plan.sample(t, self.bind, (0, 0, 0), self.reach)
                   for t in (.125, .3125, .5, .6875, .875)]
        self.assertEqual(samples[0].targets["left"].load_fraction, 1)
        self.assertEqual(samples[-1].targets["right"].load_fraction, 1)
        self.assertEqual(samples[1].targets["right"].blend, .5)
        self.assertAlmostEqual(samples[2].targets["left"].load_fraction, 2 / 3)
        self.assertEqual(samples[0].translation, (-.4, 0, 0))
        self.assertEqual(samples[-1].translation, (.4, 0, 0))
        self.assertTrue(all(math.hypot(*frame.translation[:2]) <= .4 for frame in samples))
        self.assertEqual(plan.sample(0, self.bind, (0, 0, 0), self.reach).targets, {})

    def test_height_preserves_feasible_dual_support_and_limits_drop(self):
        spec = {"contacts": [self.contact("left"), self.contact("right")],
                "maxPelvisHeight": .6}
        positions = {**self.bind, "hip_left": (-1, 0, 3), "hip_right": (1, 0, 2.9)}
        frame = self.plan(spec).sample(.5, positions, (0, 0, 0), self.reach)
        self.assertAlmostEqual(frame.translation[2], -.5)
        for side in self.chains:
            root = positions["hip_" + side]
            hip = tuple(a + b for a, b in zip(root, frame.translation))
            self.assertLessEqual(math.dist(hip, frame.targets[side].position), 2)

        limited = self.plan({**spec, "maxPelvisHeight": .1})
        self.assertAlmostEqual(limited.sample(.5, positions, (0, 0, 0), self.reach)
                               .translation[2], -.1)
        low_hip = {**self.bind, "hip_left": (-1, 0, 1)}
        extended = self.plan({**spec, "contacts": [self.contact("left")]})
        frame = extended.sample(.5, low_hip, (0, 0, 0), {"left": (1, 2)})
        self.assertAlmostEqual(frame.translation[2], .5)

    def test_conflicting_reaches_have_order_independent_compromise(self):
        contacts = [self.contact("left"), self.contact("right")]
        positions = {**self.bind, "hip_left": (-1, 0, 3), "hip_right": (1, 0, 1)}
        reach = {"left": (0, 2), "right": (1.3, 2)}
        spec = {"contacts": contacts, "maxPelvisHeight": 1}
        first = self.plan(spec).sample(.5, positions, (0, 0, 0), reach)
        second = self.plan({**spec, "contacts": contacts[::-1]}).sample(
            .5, positions, (0, 0, 0), reach)
        self.assertEqual(first, second)
        self.assertAlmostEqual(first.translation[2], .15)

    def test_clearance_only_corrects_feet_that_can_move(self):
        plan = self.plan({"contacts": [self.contact("left", end=.625, anchor=.25),
                                      self.contact("right", start=.75, anchor=.875,
                                                   blend=.0625)]})
        frame = plan.sample(.5, self.bind, (0, 0, -.1), self.reach)
        transform = lambda joint, point: point
        self.assertAlmostEqual(plan.clearance_lift("right", frame, transform), .1)
        self.assertEqual(plan.clearance_lift("left", frame, transform), 0)
        self.assertEqual(plan.clearance_lift("missing", frame, transform), 0)
        released = plan.sample(.625, self.bind, (0, 0, -.1), self.reach)
        self.assertEqual(plan.clearance_lift("left", released, transform), 0)

    def test_wrap_stays_continuous_and_cancels_declared_world_travel(self):
        spec = {"contacts": [self.contact("left", start=.75, end=.25, anchor=0)],
                "cycleTravel": [0, 2, 0]}
        plan = self.plan(spec)
        sample = lambda time: plan.sample(time, self.bind, (0, 0, 0), self.reach)
        self.assertEqual(sample(0), sample(1))
        before = sample(.875).targets["left"]
        after = sample(.125).targets["left"]
        self.assertEqual((before.blend, after.blend), (1, 1))
        self.assertAlmostEqual(before.position[1] + 2 * .875,
                               after.position[1] + 2 * 1.125)
        self.assertEqual(sample(.5).targets, {})
        ranges = air_contact_ranges(spec)
        self.assertEqual(ranges, [{"start": 0, "end": .25}, {"start": .75, "end": 1}])
        validate_air_phases([{"start": .25, "end": .75, "height": .25}], ranges, 8, True)
        with self.assertRaisesRegex(ValueError, "overlaps"):
            validate_air_phases([{"start": .1, "end": .3, "height": .25}], ranges, 8, True)

    def test_stationary_full_cycle_has_no_contact_gap(self):
        spec = {"contacts": [self.contact("left", blend=0), self.contact("right", blend=0)]}
        plan = self.plan(spec)
        self.assertEqual(plan.sample(0, self.bind, (0, 0, 0), self.reach),
                         plan.sample(1, self.bind, (0, 0, 0), self.reach))
        self.assertTrue(all(t.blend == 1 for t in plan.sample(
            0, self.bind, (0, 0, 0), self.reach).targets.values()))
        with self.assertRaisesRegex(ValueError, "stationary"):
            self.plan({**spec, "cycleTravel": [0, 1, 0]})

    def test_rejects_invalid_schedules_and_binding(self):
        wrapped = self.contact("left", start=.875, end=.25, anchor=.0625, blend=.0625)
        with self.assertRaisesRegex(ValueError, "only loops"):
            self.plan({"contacts": [wrapped]}, loop=False)
        with self.assertRaisesRegex(ValueError, "same foot"):
            self.plan({"contacts": [wrapped, self.contact("left", end=.5, anchor=.25)]})
        for update, message in [
            ({"part": "sole_right"}, "terminal joint"),
            ({"chain": "missing"}, "Unknown IK chain"),
            ({"anchor": 0}, "full-contact interval"),
            ({"blend": .6}, "half the contact"),
            ({"load": 0}, "greater than"),
            ({"orientation": [0, float("nan"), 0]}, "finite"),
        ]:
            with self.subTest(update=update), self.assertRaisesRegex(ValueError, message):
                self.plan({"contacts": [{**self.contact("left"), **update}]})


class PirateFootIKIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from a7_dataset.volume_engine.volume_animation import clip_frames, clip_samples
        from a7_dataset.volume_engine.volume_rig_spec import compile_rig
        from a7_dataset.volume_engine.volumetric import mesh

        example = Path(__file__).resolve().parents[1] / "examples" / "volume_engine" / "abyssal_pirate" / "volume_ik_pilot.py"
        recipe, clips, ik_recipe, ik_clips = runpy.run_path(str(example))["pirate_pilot"]()
        cls.triangles = mesh(recipe)
        rig = compile_rig(recipe['rig'], {name for name, _, _ in cls.triangles})
        cls.ik_rig = compile_rig(ik_recipe['rig'], {name for name, _, _ in cls.triangles})
        cls.baseline = {clip["id"]: list(clip_frames(cls.triangles, rig, clip)) for clip in clips}
        cls.clips = {clip["id"]: clip for clip in ik_clips}
        cls.samples = {name: list(clip_samples(cls.triangles, cls.ik_rig, clip))
                       for name, clip in cls.clips.items()}

    @staticmethod
    def foot_vertices(frame, side):
        return [p for part, _, vertices in frame if part in {"sole_" + side, "boot_" + side}
                for p in vertices]

    def assert_plant(self, samples, side, indices):
        frames = [self.foot_vertices(samples[index].triangles, side) for index in indices]
        for frame in frames:
            self.assertAlmostEqual(min(point[2] for point in frame), 0, places=5)
            self.assertLess(max(math.dist(a, b) for a, b in zip(frames[0], frame, strict=True)),
                            1e-5)

    def test_walk_locks_both_feet_at_weight_transfer(self):
        walk = self.samples["walk"]
        self.assert_plant(walk, "r", (0, 1, 2, 3, 4))
        self.assert_plant(walk, "l", (4, 5, 6, 7, 0))
        self.assertNotEqual(walk[0].triangles, self.baseline["walk"][0])

    def test_run_keeps_alternating_support_and_existing_air(self):
        run = self.samples["run"]
        self.assert_plant(run, "r", (1, 2))
        self.assert_plant(run, "l", (5, 6))
        for index in (3, 7):
            for a, b in zip(run[index].triangles, self.baseline["run"][index], strict=True):
                self.assertEqual(a[:2], b[:2])
                self.assertLess(max(math.dist(v, w) for v, w in zip(a[2], b[2], strict=True)),
                                1e-10)
            feet = self.foot_vertices(run[index].triangles, "r")
            feet += self.foot_vertices(run[index].triangles, "l")
            self.assertAlmostEqual(min(point[2] for point in feet), .18)

    def test_pelvis_motion_does_not_push_swing_feet_through_the_ground(self):
        for name, samples in self.samples.items():
            for index, sample in enumerate(samples):
                for side in ("r", "l"):
                    with self.subTest(clip=name, frame=index, foot=side):
                        bottom = min(p[2] for p in self.foot_vertices(sample.triangles, side))
                        self.assertGreaterEqual(bottom, -1e-6)

    def test_walk_and_run_preserve_mesh_identity_lengths_and_loop_continuity(self):
        from a7_dataset.volume_engine.volume_animation import clip_samples

        identity = [(part, material) for part, material, _ in self.triangles]
        for name, samples in self.samples.items():
            observed = list(clip_samples(self.triangles, self.ik_rig, self.clips[name],
                                         include_endpoint=True))
            self.assertEqual(samples, observed[:-1])
            self.assertEqual(samples[0].triangles, observed[-1].triangles)
            self.assertEqual(samples[0].joints, observed[-1].joints)
            for frame in samples:
                self.assertEqual([(part, material) for part, material, _ in frame.triangles],
                                 identity)
            for side in ("r", "l"):
                names = [joint + "_" + side for joint in ("hip", "knee", "ankle")]
                for parent, child in zip(names, names[1:]):
                    expected = math.dist(self.ik_rig.joints[parent].pivot,
                                         self.ik_rig.joints[child].pivot)
                    for frame in samples:
                        self.assertAlmostEqual(math.dist(frame.joints[parent], frame.joints[child]),
                                               expected)
                ankles = [frame.joints[names[-1]] for frame in samples]
                self.assertLessEqual(math.dist(ankles[-1], ankles[0]),
                                     max(math.dist(a, b) for a, b in zip(ankles, ankles[1:])) + 1e-7)
