"""Native appearance settings on independently extruded assemblies."""
import base64
import copy
from io import BytesIO
import unittest
from unittest.mock import patch

from PIL import Image

from a7_dataset import foundation_assembly as assembly
from a7_dataset import foundation_extrusion_preview as projection
from a7_dataset.volume_engine.volumetric import mesh, render
from test_foundation_extrusion import source


def scene():
    part=source()
    camera=part.pop("camera")
    return {"contract":assembly.CONTRACT,"camera":camera,
            "parts":[{"id":"plate","depth_center":0,"source":part}]}


class AssemblyAppearanceTests(unittest.TestCase):
    def test_legacy_recipe_unchanged_by_absent_fields(self):
        r=assembly.solve(scene())
        self.assertNotIn("lighting",r["recipe"])
        self.assertNotIn("materialProfiles",r["recipe"])

    def test_profiles_and_lighting_are_preserved_not_geometry(self):
        original=scene()
        data=copy.deepcopy(original)
        data["lighting"]={"direction":[-.5,-.5,.7],"ambient":.4,"diffuse":.6,"specular":.2,"shadows":True}
        data["parts"][0]["material_profile"]={"texture":"stone","contrast":.25,"roughness":.9,
            "mossCoverage":.3,"mossColor":[40,110,35],"saturation":1.2}
        before=copy.deepcopy(data)
        plain=assembly.solve(original)
        result=assembly.solve(data)
        self.assertEqual(data,before)
        self.assertEqual(result["recipe"]["lighting"],data["lighting"])
        self.assertEqual(result["recipe"]["materialProfiles"]["surface_0"],data["parts"][0]["material_profile"])
        self.assertEqual(mesh(result["recipe"]),mesh(plain["recipe"]))
        self.assertEqual(result["metrics"],plain["metrics"])
        self.assertNotEqual(result["recipe_sha256"],plain["recipe_sha256"])

    def test_invalid_settings_rejected_before_mesh(self):
        for key,value in (("lighting",{"shadows":1}),("lighting",{"direction":[0,0,0]}),
                          ("lighting",{"ambient":2}),("lighting",None),
                          ("material_profile",{"roughness":True}),("material_profile",{"texture":"unknown"}),
                          ("material_profile",{"mossCoverage":.5}),("material_profile",{"toneSteps":2.5})):
            with self.subTest(key=key,value=value):
                data=scene()
                (data if key=="lighting" else data["parts"][0])[key]=value
                with patch.object(assembly.extrusion,"solve",side_effect=AssertionError("mesh built before validation")):
                    with self.assertRaises(ValueError):
                        assembly.solve(data)

    def test_appearance_changes_rgb_without_changing_alpha(self):
        data=scene()
        data["lighting"]={"ambient":.2,"diffuse":0,"specular":0}
        plain=assembly.preview({"source":data,"size":48,"supersample":1})
        data["parts"][0]["material_profile"]={"emission":.6}
        lit=assembly.preview({"source":data,"size":48,"supersample":1})
        self.assertNotEqual(plain["atlas"]["sha256"],lit["atlas"]["sha256"])
        def decode(result):
            return Image.open(BytesIO(base64.b64decode(result["atlas"]["base64"])))
        with decode(plain) as a,decode(lit) as b:
            self.assertEqual(a.getchannel("A").tobytes(),b.getchannel("A").tobytes())
            self.assertNotEqual(a.tobytes(),b.tobytes())
        self.assertFalse(lit["art_approved"])

    def test_shared_shadow_map_matches_each_native_projection(self):
        data=scene()
        data["lighting"]={"shadows":True,"direction":[-.4,-.5,.7]}
        r=assembly.solve(data)
        recipe=r["recipe"]
        triangles=mesh(recipe)
        with patch.object(projection,"ShadowMap",wraps=projection.ShadowMap) as constructor:
            output=projection.render_atlas(recipe,triangles,48,1)
            self.assertEqual(constructor.call_count,1)
        with Image.open(BytesIO(base64.b64decode(output["atlas"]["base64"]))) as atlas:
            for view in output["views"]:
                x,y,w,h=view["rect"]
                with render(recipe,triangles,view["direction"],48) as expected:
                    self.assertEqual(atlas.crop((x,y,x+w,y+h)).tobytes(),expected.tobytes())

    def test_profile_names_follow_parts_not_input_ids(self):
        data=scene()
        second=copy.deepcopy(data["parts"][0])
        second["id"]="other"
        second["depth_center"]=.4
        second["material_profile"]={"texture":"marble","contrast":.2}
        data["parts"].append(second)
        result=assembly.solve(data)
        self.assertEqual(result["recipe"]["materialProfiles"],{"surface_1":second["material_profile"]})
