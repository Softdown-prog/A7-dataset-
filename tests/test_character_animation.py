import math
import unittest
from unittest.mock import patch
from a7_dataset.character_animation import rotations, sample, prepare, JOB
from a7_dataset.directional_batch import semantic_hash, DIRECTIONS
from a7_dataset.anatomy import PARENTS


class CharacterAnimationTests(unittest.TestCase):
    def test_interpolation_and_baseline(self):
        track = [{"frame":0,"rotations":{}},{"frame":4,"rotations":{"left_forearm":1.0}}]
        assert sample(track,2,{"head":.3})["left_forearm"] == .5
        assert sample(track,2,{"head":.3})["head"] == .3
        assert set(sample(track,2,{})) == set(PARENTS)

    def test_reject_unknown_or_invalid_joint(self):
        with self.assertRaises(ValueError):
            rotations({}, {"unknown":0})
        with self.assertRaises(ValueError):
            rotations({}, {"head":math.inf})

    @patch("a7_dataset.character_animation.inspect_job", return_value=None)
    def test_prepare_closes_loop_and_does_not_mutate_source(self, _inspect_job):
        views = {"canvas":96,"views":{d:{"pose":{"rotations":{}}} for d in DIRECTIONS}}
        track = [{"frame":0,"rotations":{}},{"frame":2,"rotations":{"head":.2}},
                 {"frame":4,"rotations":{}}]
        job = {"contract":JOB,"clipId":"walk","viewsJob":views,
               "viewsJobSha256":semantic_hash(views),"frameCount":4,"frameDurationMs":120,
               "loop":True,"maxJointStepPx":10,"tracks":{d:track[:] for d in DIRECTIONS}}
        frames = prepare(job,semantic_hash(job))
        assert len(frames)==4
        assert frames[1]["views"]["south"]["pose"]["rotations"]["head"]==.1
        assert views["views"]["south"]["pose"]["rotations"]=={}
        job["tracks"]["south"]=[*track[:-1],{"frame":4,"rotations":{"head":.1}}]
        with self.assertRaisesRegex(ValueError, "loop"):
            prepare(job,semantic_hash(job))
