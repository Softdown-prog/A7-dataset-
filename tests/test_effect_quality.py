import unittest

import numpy as np

from a7_dataset.effect_quality import Quality


class EffectQualityTests(unittest.TestCase):
    def test_four_resolutions(self):
        for size in (32,96,256,512):
            with self.subTest(size=size):
                a=np.zeros((size,size,4),np.uint8)
                a[4:12,4:12]=[255,0,0,255]
                b=a.copy()
                b[0,0,:3]=[255,255,255]
                q=Quality(True)
                for p in (a,b,a,b):
                    q.add(p)
                r=q.report()
                self.assertEqual(r["unique_visual_frames"],1)
                self.assertEqual(r["loop_seam_delta"],0)
                self.assertEqual(r["duplicate_frames"],[1,2,3])
                self.assertFalse(r["edge_contact_frames"])
                q=Quality(True)
                for color in (0,64,128,255):
                    p=a.copy()
                    p[4:12,4:12,:3]=color
                    q.add(p)
                r=q.report()
                self.assertEqual(r["unique_visual_frames"],4)
                self.assertAlmostEqual(r["loop_seam_delta"],.75)
                self.assertGreater(r["loop_seam_over_median"],2)
                q=Quality(False)
                for p in (np.zeros_like(a),a,b,np.roll(a,-4,axis=0)):
                    q.add(p)
                r=q.report()
                self.assertEqual(r["blank_frames"],[0])
                self.assertEqual(r["edge_contact_frames"],[3])
                self.assertIsNone(r["loop_seam_delta"])
                q=Quality(True)
                q.add(a)
                with self.assertRaises(ValueError):
                    q.add(a[:-1])

    def test_timeline_and_real_review(self):
        from a7_dataset import drawing_effect_animation as temporal
        from a7_dataset.effect_review import review
        for family in temporal.OPERATORS:
            with self.subTest(family=family):
                clip=temporal.example(family)
                clip["frame_count"]=4
                r=review(clip)
                self.assertTrue(r["timeline"]["endpoint_scene_equal"])
                self.assertTrue(r["timeline"]["topology_stable"])
                self.assertGreater(r["channels"]["effects"]["unique_visual_frames"],1)
                self.assertEqual(r["channels"]["effects"]["blank_frames"],[])
                self.assertEqual(len(r["frame_render_ms"]),4)
                self.assertFalse(r["art_approved"])
