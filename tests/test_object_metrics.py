import unittest
from copy import deepcopy
import numpy as np
from a7_dataset.batch import recipe_for
from a7_dataset.object_metrics import compare_structure
from a7_dataset.object_model_contract import decode_heads
from a7_dataset.object_vector import HEADS,MAX_PARTS,FIELDS,normalize_object,reconstruct_object
from a7_dataset.supervised import condition

class ObjectMetricsTests(unittest.TestCase):
    def test_identity_and_variant(self):
        _,a=recipe_for(729,3,96,"objects-v2")
        _,b=recipe_for(729,9,96,"objects-v2")
        m=compare_structure(a,a)
        for k in ("part_count_exact","role_f1","edge_f1","visible_part_iou","shape_match_all_roles","material_match_all_roles","contact_edge_coverage"):
            self.assertEqual(m[k],1.)
        self.assertEqual(m["contact_distance_px_matched"],0.)
        m=compare_structure(a,b)
        self.assertLess(m["role_f1"],1.)
        self.assertLess(m["edge_f1"],1.)
    def test_topology_is_explicit(self):
        _,recipe=recipe_for(729,0,96,"objects-v2")
        attrs=condition(recipe)["attributes"]
        heads={"count":np.zeros(MAX_PARTS-1),"light":np.zeros(2),
               "values":np.zeros((MAX_PARTS,len(FIELDS))),"contacts":np.zeros((MAX_PARTS,2)),
               **{k:np.zeros((MAX_PARTS,n)) for k,n in HEADS.items()}}
        raw,changes=decode_heads(attrs,heads)
        self.assertEqual(changes,0)
        self.assertEqual(raw["parts"][1]["parent"],0)
        graph,changes=decode_heads(attrs,heads,"topology")
        self.assertGreater(changes,0)
        self.assertEqual(graph["parts"][1]["parent"],1)
        self.assertNotEqual(graph["parts"][0]["role"],graph["parts"][1]["role"])
        self.assertEqual(raw["parts"][1]["values"],graph["parts"][1]["values"])
        self.assertEqual(raw["parts"][1]["contact"],graph["parts"][1]["contact"])
