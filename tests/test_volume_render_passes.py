import copy
from io import BytesIO
import unittest

import numpy as np
from PIL import Image

from a7_dataset.volume_engine import volumetric as volume
from a7_dataset.volume_engine.volume_render_passes import build
from a7_dataset.batch import digest


def fixture():
    return {"contract":"A7_VOLUMETRIC_V1","camera":{"target":[0,0,0],"span":4,"elevation":30},
            "materials":{"metal":[130,140,150],"crystal":[40,180,220]},
            "materialProfiles":{"metal":{"metallic":.7,"texture":"grain","contrast":.2,
                                         "reliefPattern":"grooves","reliefStrength":.2,"reliefFrequency":8},
                                "crystal":{"emission":.7}},
            "parts":[{"id":"back","kind":"box","material":"metal","center":[0,0,0],"radii":[.8,.4,.8]},
                     {"id":"front","kind":"box","material":"crystal","center":[0,-.6,0],"radii":[.3,.2,.3]}]}


def pixels(raw):
    with Image.open(BytesIO(raw)) as im:
        return np.array(im)


class VolumePassTests(unittest.TestCase):
    def test_same_z_buffer_as_legacy(self):
        recipe=fixture()
        manifest, channels=build(recipe,"south",96)
        old,ids=volume.render(recipe,volume.mesh(recipe),"south",96,return_part_ids=True)
        a=np.array(ids).astype(np.uint16)
        owners=a[...,0]+256*a[...,1]
        self.assertTrue(np.array_equal(pixels(channels["beauty"]),np.array(old)))
        self.assertTrue(np.array_equal(pixels(channels["part_ids"]),owners))
        self.assertTrue(np.array_equal(pixels(channels["coverage"]),np.array(old)[...,3]))
        self.assertEqual(owners[48,48],2)
        emission=pixels(channels["emissive"])
        self.assertTrue(emission[owners==2,:3].any())
        self.assertFalse(emission[owners==1,:3].any())
        self.assertFalse(emission[owners==0].any())
        self.assertFalse(manifest["channels"]["height"]["available"])
        self.assertEqual(manifest["channels"]["part_ids"]["format"],"L16")
        for k,raw in channels.items():
            self.assertEqual(manifest["channels"][k]["sha256"],digest(raw))
            self.assertEqual(pixels(raw).shape[:2],(96,96))

    def test_light_invariance_and_shared_depth_range(self):
        recipe=fixture()
        m,a=build(recipe,"south",64)
        changed=copy.deepcopy(recipe)
        changed["lighting"]={"direction":[0,0,1],"ambient":.9,"diffuse":.1}
        _,b=build(changed,"south",64)
        self.assertNotEqual(a["beauty"],b["beauty"])
        for k in a.keys()-{"beauty"}:
            self.assertEqual(a[k],b[k],k)
        for direction in volume.DIRECTIONS:
            other,_=build(recipe,direction,32)
            self.assertEqual(m["camera_depth"]["range"],other["camera_depth"]["range"])
        with self.assertRaises(ValueError):
            build(recipe,"south",32,depth_range=[-.01,.01])

    def test_normals_and_group_ids(self):
        recipe=fixture()
        spec={"contract":"A7_VOLUME_MASK_SPEC_V1","slots":{"body":["back"],"equipment":["front"]}}
        m,a=build(recipe,"south",64,depth_range=[-3,3],mask_spec=spec)
        self.assertEqual(m["mask_groups"]["slots"]["equipment"],[2])
        mask=pixels(a["coverage"])>0
        normal=pixels(a["normal"])[mask,:3]/127.5-1
        self.assertLess(np.max(np.abs(np.linalg.norm(normal,axis=1)-1)),.015)
        self.assertEqual(m["camera_depth"]["range"],[-3,3])
        self.assertFalse(m["art_approved"])

    def test_panel_route(self):
        from a7_dataset.panel import route
        result=route(None,"POST","/api/v1/volume-render-passes-preview",
                     {"recipe":fixture(),"direction":"south","size":32})
        self.assertEqual(result["manifest"]["backend"],"volume-zbuffer-v1")
