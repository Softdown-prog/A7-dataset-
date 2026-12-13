"""Optional real Graphics Core integration; no art promotion."""
import unittest

from a7_dataset.graphics_core import effect_animation
from a7_dataset.effect_review import review


class IntegratedEffectAuditTests(unittest.TestCase):
    def test_composite_review(self):
        if not effect_animation.capabilities()["available"]:
            self.skipTest("optional Skia unavailable")
        for family in effect_animation.temporal.OPERATORS:
            with self.subTest(family=family):
                clip=effect_animation.example(family)
                clip["effect"]["frame_count"]=4
                result=review(clip,composite=True)
                self.assertEqual(len(result["composition_integrity"]),4)
                self.assertTrue(all(x["channels_checked"]==10 for x in result["composition_integrity"]))
                self.assertFalse(result["art_approved"])
