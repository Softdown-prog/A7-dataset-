"""Controlled appearance comparison with unchanged geometry and alpha."""
import copy
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np

from a7_dataset import foundation_appearance_comparison as comparison
from a7_dataset import foundation_assembly as assembly
from test_assembly_appearance import scene


class AppearanceComparisonTests(unittest.TestCase):
    def test_default_comparison_identical(self):
        request={"source":scene(),"size":32,"supersample":1}
        result=comparison.compare(request)
        self.assertEqual(result["baseline"]["atlas"],result["applied"]["atlas"])
        self.assertTrue(result["metrics"]["alpha_equal"])
        self.assertGreater(result["metrics"]["overall"]["opaque_pixels"],0)
        self.assertEqual(result["metrics"]["overall"]["changed_pixels"],0)
        self.assertEqual(result["metrics"]["overall"]["mean_absolute_rgb_delta"],0)
        self.assertFalse(result["art_approved"])

    def test_applied_appearance_matches_regular_preview_and_preserves_input(self):
        source=scene()
        source["lighting"]={"ambient":.2,"diffuse":0,"specular":0}
        source["parts"][0]["material_profile"]={"emission":.5}
        request={"source":source,"size":48,"supersample":2}
        before=copy.deepcopy(request)
        result=comparison.compare(request)
        self.assertEqual(request,before)
        self.assertEqual(result["applied"],assembly.preview(request))
        self.assertTrue(result["metrics"]["alpha_equal"])
        self.assertNotEqual(result["baseline"]["atlas"]["sha256"],result["applied"]["atlas"]["sha256"])
        self.assertGreater(result["metrics"]["overall"]["changed_pixels"],0)
        self.assertEqual(result["metrics"]["overall"]["opaque_pixels"],
                         sum(v["opaque_pixels"] for v in result["metrics"]["views"]))
        self.assertEqual(result["metrics"]["overall"]["changed_pixels"],
                         sum(v["changed_pixels"] for v in result["metrics"]["views"]))

    def test_metric_domain_and_alpha_mismatch(self):
        a=np.array([[[10,20,30,255],[1,2,3,128],[0,0,0,0]]],dtype=np.uint8)
        b=a.copy()
        b[0,0,:3]=[40,50,60]
        b[0,1,:3]=[200,200,200]
        result=comparison.metrics(a,b)
        self.assertEqual(result["opaque_pixels"],1)
        self.assertEqual(result["changed_pixels"],1)
        self.assertEqual(result["mean_absolute_rgb_delta"],30)
        self.assertIsNone(comparison.metrics(a[:,1:],b[:,1:])["changed_fraction"])
        b[0,1,3]=127
        with self.assertRaisesRegex(ValueError,"alpha"):
            comparison.metrics(a,b)

    def test_one_shared_mesh_for_both_atlases(self):
        request={"source":scene(),"size":32,"supersample":1}
        with patch.object(comparison.projection,"render_atlas",wraps=comparison.projection.render_atlas) as renderer:
            comparison.compare(request)
            self.assertEqual(renderer.call_count,2)
            self.assertIs(renderer.call_args_list[0].args[1],renderer.call_args_list[1].args[1])

    def test_authenticated_comparison(self):
        from a7_dataset import panel
        with TemporaryDirectory() as tmp:
            root=Path(tmp)/"library"
            token="appearance-comparison-test-token"
            client=panel.create_app(root,token).test_client()
            headers={"Authorization":"Bearer "+token}
            url="/api/v1/foundation-appearance-comparison"
            request={"source":scene(),"size":32,"supersample":1}
            self.assertEqual(client.post(url,json=request).status_code,401)
            result=client.post(url,json=request,headers=headers)
            self.assertEqual(result.status_code,200)
            self.assertEqual(result.json,comparison.compare(request))
            self.assertEqual(client.get("/api/v1/capabilities",headers=headers).json["foundation_assembly"]["comparison"],
                             comparison.capabilities())
            self.assertFalse(root.exists())
