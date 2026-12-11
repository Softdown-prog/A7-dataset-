import copy
import math

from pathlib import Path
import tempfile
import unittest
from PIL import Image

from a7_dataset.volume_engine.volume_animation import clip_frames, clip_samples
from a7_dataset.volume_engine.volume_animation_preview import run
from a7_dataset.volume_engine.volume_geometry import rotate_xyz
from a7_dataset.volume_engine.volume_rig_spec import compile_rig
from a7_dataset.volume_engine.volumetric import DIRECTIONS, mesh, render


def _joint(name, pivot, parent=None):
    return {"name": name, "pivot": pivot, "parent": parent}


def _box(name, material, center, radii):
    return {"id": name, "kind": "box", "material": material, "center": center, "radii": radii}


def fighter_recipe():
    right = [[-.44, 0, 1.43], [-.63, .30, 1.12], [-.58, .58, 1.20]]
    left = [[.44, 0, 1.43], [.63, .30, 1.12], [.58, .58, 1.20]]
    grip = [.56, .62, 1.20]
    return {
        "contract": "A7_VOLUMETRIC_V1",
        "assetId": "synthetic_fighter",
        "materials": {"cloth": [35, 75, 110], "leather": [125, 75, 42], "steel": [167, 164, 140]},
        "camera": {"elevation": 26, "span": 3.2, "target": [0, .25, .95]},
        "parts": [
            _box("base", "leather", [.08, -.11, .12], [.24, .17, .12]),
            _box("torso", "cloth", [0, 0, 1.04], [.42, .17, .40]),
            {"id": "sleeve", "kind": "tube", "material": "cloth",
             "points": right, "radii": [.105, .09, .07], "sides": 8},
            _box("main_hand", "leather", right[-1], [.075, .08, .075]),
            _box("off_hand", "leather", grip, [.075, .08, .075]),
            _box("sword", "steel", [-.28, .59, 1.21], [.54, .037, .036]),
            _box("shield", "steel", [.77, .42, 1.08], [.065, .23, .30]),
            _box("latch", "leather", [.83, .43, 1.13], [.048, .055, .096]),
        ],
        "rig": {
            "contract": "A7_VOLUME_RIG_V1",
            "joints": [
                _joint("root", [0, 0, .80]),
                _joint("right_shoulder", right[0], "root"),
                _joint("right_elbow", right[1], "right_shoulder"),
                _joint("right_wrist", right[2], "right_elbow"),
                _joint("left_shoulder", left[0], "root"),
                _joint("left_elbow", left[1], "left_shoulder"),
                _joint("left_wrist", left[2], "left_elbow"),
                _joint("shield_hinge", [.78, .39, 1.07], "left_elbow"),
            ],
            "bindings": {"base": "root", "torso": "root", "sleeve": "right_shoulder",
                         "main_hand": "right_wrist", "off_hand": "left_wrist",
                         "sword": "right_wrist", "shield": "left_elbow", "latch": "shield_hinge"},
            "skinChains": {"sleeve": ["right_shoulder", "right_elbow", "right_wrist"]},
            "ikChains": {
                "right_arm": {"joints": ["right_shoulder", "right_elbow", "right_wrist"],
                              "limits": [[8, 145]], "pole": [-.98, .22, .88]},
                "left_arm": {"joints": ["left_shoulder", "left_elbow", "left_wrist"],
                             "limits": [[8, 145]], "pole": [.98, .22, .88]},
            },
            "equipmentContacts": {
                "primary_grip": {"part": "sword", "socket": right[-1],
                                 "joint": "right_wrist", "effector": right[-1]},
                "secondary_grip": {"part": "sword", "socket": [.10, .60, 1.22],
                                   "chain": "left_arm", "effector": grip, "orientation": [0, 0, 0]},
                "shield_strap": {"part": "shield", "socket": [.70, .40, 1.11],
                                 "joint": "left_elbow", "effector": [.70, .40, 1.11]},
            },
        },
    }


def _clip(name, *, loop=False, keys=None):
    return {
        "contract": "A7_VOLUME_CLIP_V1", "id": name, "loop": loop,
        "frameCount": 4 if loop else 5, "frameDurationMs": 50, "groundParts": ["base"],
        "keyframes": keys or [{"time": 0, "rotations": {}}, {"time": 1, "rotations": {}}],
    }


def _attack():
    clip = _clip("attack", loop=True)
    rest = {"position": [-.58, .58, 1.20], "orientation": [0, 0, 0]}
    clip["ikTargets"] = {"right_arm": [
        {"time": 0, **rest},
        {"time": .5, "position": [-.52, .45, 1.43], "orientation": [8, -6, 13]},
        {"time": 1, **rest},
    ]}
    clip["equipmentContacts"] = {"primary_grip": 1, "secondary_grip": 1}
    return clip


def _part_vertices(triangles, part):
    return {point for name, _, vertices in triangles if name == part for point in vertices}


def _center(triangles, part):
    points = _part_vertices(triangles, part)
    return tuple(sum(axis) / len(axis) for axis in zip(*points))


def _edge_lengths(triangles, part):
    return [math.dist(a, b)
            for name, _, vertices in triangles if name == part
            for a, b in zip(vertices, vertices[1:] + vertices[:1])]


def rig_for_recipe(recipe, triangles):
    return compile_rig(recipe["rig"], {name for name, _, _ in triangles})


class VolumeIKIntegrationTests(unittest.TestCase):
    def assert_close(self, actual, expected, *, rel_tol=1e-6, abs_tol=1e-12):
        if isinstance(expected, (tuple, list)):
            self.assertEqual(len(actual), len(expected))
            for value, target in zip(actual, expected, strict=True):
                self.assert_close(value, target, rel_tol=rel_tol, abs_tol=abs_tol)
        else:
            self.assertTrue(math.isfinite(actual) and math.isfinite(expected)
                            and abs(actual - expected) <= max(abs_tol, rel_tol * abs(expected)),
                            f"{actual!r} != {expected!r} within original tolerance")

    def test_two_hand_attack_follows_the_animated_sword_socket(self):
        fighter = fighter_recipe()
        bind = mesh(fighter)
        rig = rig_for_recipe(fighter, bind)
        clip = _attack()
        samples = list(clip_samples(bind, rig, clip, include_endpoint=True))

        self.assertTrue([sample.time for sample in samples] == [0, .25, .5, .75, 1])
        self.assertTrue(samples[0].triangles == samples[-1].triangles)
        self.assertTrue(samples[0].joints == samples[-1].joints)
        self.assertTrue(len(list(clip_frames(bind, rig, clip))) == 4)
        self.assert_close(samples[2].joints["right_wrist"], (-.52, .45, 1.43))
        self.assertTrue(math.dist(samples[0].joints["left_wrist"], samples[2].joints["left_wrist"]) > .1)
        expected_offset = rotate_xyz((.68, .02, .02), (8, -6, 13))
        expected_grip = tuple(a + b for a, b in zip((-.52, .45, 1.43), expected_offset))
        self.assert_close(_center(samples[2].triangles, "off_hand"), expected_grip)

        for sample in samples:
            self.assert_close(sample.equipment_contacts["primary_grip"], 0, rel_tol=0, abs_tol=1e-8)
            self.assert_close(sample.equipment_contacts["secondary_grip"], 0, rel_tol=0, abs_tol=1e-8)
            self.assert_close(_edge_lengths(sample.triangles, "sword"), _edge_lengths(bind, "sword"))
            for chain in rig.ik_chains.values():
                for a, b in zip(chain.joints, chain.joints[1:]):
                    self.assert_close(math.dist(sample.joints[a], sample.joints[b]), math.dist(rig.joints[a].pivot, rig.joints[b].pivot))

    def test_shield_stays_rigid_and_latch_articulates_under_a_solved_arm(self):
        fighter = fighter_recipe()
        bind = mesh(fighter)
        rig = rig_for_recipe(fighter, bind)
        clip = _clip("raise_shield", keys=[
            {"time": 0, "rotations": {}},
            {"time": 1, "rotations": {"shield_hinge": [0, 0, 70]}},
        ])
        clip["ikTargets"] = {"left_arm": [
            {"time": 0, "position": [.58, .58, 1.20]},
            {"time": 1, "position": [.21, .44, 1.62]},
        ]}
        clip["equipmentContacts"] = {"shield_strap": 1}
        samples = list(clip_samples(bind, rig, clip))

        self.assertTrue(math.dist(samples[0].joints["left_elbow"], samples[-1].joints["left_elbow"]) > .1)
        self.assertTrue(math.dist(_center(samples[0].triangles, "shield"),
                         _center(samples[-1].triangles, "shield")) > .1)
        for sample in samples:
            self.assert_close(sample.equipment_contacts["shield_strap"], 0, rel_tol=0, abs_tol=1e-8)
            for part in ("shield", "latch"):
                self.assert_close(_edge_lengths(sample.triangles, part), _edge_lengths(bind, part))

        closed = copy.deepcopy(clip)
        closed["keyframes"][-1]["rotations"] = {}
        closed_end = list(clip_samples(bind, rig, closed))[-1]
        self.assertTrue(_center(samples[-1].triangles, "shield") == _center(closed_end.triangles, "shield"))
        self.assertTrue(math.dist(_center(samples[-1].triangles, "latch"),
                         _center(closed_end.triangles, "latch")) > .04)

    def test_skinned_ik_export_preserves_part_ids_and_masks_in_four_real_views(self):
        fighter = fighter_recipe()
        tmp_path = Path(self.enterContext(tempfile.TemporaryDirectory()))
        bind = mesh(fighter)
        rig = rig_for_recipe(fighter, bind)
        clip = _attack()
        posed = list(clip_frames(bind, rig, clip))[2]
        rigid_recipe = copy.deepcopy(fighter)
        del rigid_recipe["rig"]["skinChains"]
        rigid = list(clip_frames(bind, rig_for_recipe(rigid_recipe, bind), clip))[2]
        self.assertTrue(_part_vertices(posed, "sleeve") != _part_vertices(rigid, "sleeve"))

        by_vertex = {}
        for (name, material, original), (new_name, new_material, solved) in zip(bind, posed, strict=True):
            self.assertTrue((name, material) == (new_name, new_material))
            if name == "sleeve":
                for source, destination in zip(original, solved, strict=True):
                    self.assertTrue(by_vertex.setdefault(source, destination) == destination)

        spec = {"contract": "A7_VOLUME_MASK_SPEC_V1",
                "slots": {"clothing": ["torso", "sleeve"],
                          "equipment": ["sword", "shield", "latch"],
                          "fixed": ["base", "main_hand", "off_hand"]},
                "equipmentSlots": {"sword": ["sword"], "shield": ["shield", "latch"],
                                   "fixed": ["base", "torso", "sleeve", "main_hand", "off_hand"]}}
        manifest, = run(fighter, [clip], tmp_path / "preview", size=96, mask_spec=spec)
        self.assertTrue(set(manifest["directions"]) == set(DIRECTIONS))
        actual = {}
        visible_codes = set()
        for direction, frames in manifest["directions"].items():
            self.assertTrue(len(frames) == clip["frameCount"])
            with Image.open(tmp_path / "preview" / clip["id"] / frames[2]) as image:
                self.assertTrue(image.mode == "RGBA" and image.size == (96, 96))
                self.assertTrue(image.getpixel((0, 0))[3] == 0)
                actual[direction] = image.copy()
            preview, owners = render(fighter, posed, direction, 96, return_part_ids=True)
            self.assertTrue(preview.tobytes() == actual[direction].tobytes())
            codes = [r | g << 8 for r, g, _ in owners.getdata()]
            self.assertTrue(all(bool(code) == bool(alpha)
                       for code, alpha in zip(codes, preview.getchannel("A").getdata(), strict=True)))
            visible_codes.update(codes)
            entry = manifest["masks"]["directions"][direction][2]
            self.assertEqual(entry["frameIndex"], 2)
            self.assertEqual(entry["beauty"], frames[2])
            folder = tmp_path / "preview" / clip["id"]
            with Image.open(folder / entry["partIds"]) as saved_ids:
                self.assertEqual(saved_ids.tobytes(), owners.tobytes())
            for family, groups in manifest["masks"]["groups"].items():
                for name, members in groups.items():
                    selected = {o["code"] for o in manifest["masks"]["objects"]
                                if o["part"] in members}
                    with Image.open(folder / entry[family][name]) as mask:
                        self.assertEqual(mask.mode, "L")
                        self.assertEqual(list(mask.getdata()),
                                         [255 if code in selected else 0 for code in codes])

        part_codes = {part["id"]: i for i, part in enumerate(fighter["parts"], 1)}
        self.assertTrue({part_codes[name] for name in ("sleeve", "sword", "shield")} <= visible_codes)
        self.assertTrue(visible_codes <= {0, *part_codes.values()})
        self.assertTrue(len({image.tobytes() for image in actual.values()}) == 4)
        self.assertTrue(actual["east"].tobytes() != actual["west"].transpose(Image.Transpose.FLIP_LEFT_RIGHT).tobytes())

    def test_v1_fk_recipes_produce_identical_frames_with_inactive_ik(self):
        fighter = fighter_recipe()
        bind = mesh(fighter)
        rig = rig_for_recipe(fighter, bind)
        earlier = copy.deepcopy(fighter)
        del earlier["rig"]["ikChains"]
        del earlier["rig"]["equipmentContacts"]
        legacy_rig = rig_for_recipe(earlier, mesh(earlier))
        clip = _clip("legacy", keys=[
            {"time": 0, "rotations": {}},
            {"time": 1, "rotations": {"root": [0, 0, 15], "right_elbow": [10, -10, 20]}},
        ])
        inactive = copy.deepcopy(clip)
        inactive["ikTargets"] = {"right_arm": [
            {"time": 0, "position": [0, 0, 1], "blend": 0},
            {"time": 1, "position": [0, 0, 1], "blend": 0},
        ]}
        inactive["equipmentContacts"] = {"secondary_grip": 0}
        expected = list(clip_frames(bind, legacy_rig, clip))
        self.assertTrue(list(clip_frames(bind, rig, clip)) == expected)
        self.assertTrue(list(clip_frames(bind, rig, inactive)) == expected)

    def test_partial_blend_loop_repeats_the_exact_ik_pose(self):
        fighter = fighter_recipe()
        bind = mesh(fighter)
        rig = rig_for_recipe(fighter, bind)
        clip = _attack()
        track = clip["ikTargets"]["right_arm"]
        for endpoint in (track[0], track[-1]):
            endpoint.update(blend=.01, orientation=[17, 11, 38], position=[-.48, .54, 1.37])
        track[1].update(blend=.99, orientation=[17, 11, 38.05])

        samples = list(clip_samples(bind, rig, clip, include_endpoint=True))
        self.assertTrue(samples[0].joints == samples[-1].joints)
        self.assertTrue(samples[0].triangles == samples[-1].triangles)


if __name__ == "__main__":
    unittest.main()
