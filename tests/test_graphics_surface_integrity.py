import copy
from io import BytesIO
import unittest

import numpy as np
from PIL import Image

from a7_dataset.graphics_core import surface_integrity as integrity
from a7_dataset.maps import encode
from a7_dataset.batch import digest
from test_graphics_surface_bundle import fixture


class SurfaceIntegrityTests(unittest.TestCase):
    def test_valid_maps_and_lit(self):
        _,m,maps,report,raw,_=fixture(True)
        integrity.validate(m,maps,lit=raw,lit_receipt=report["image"])

    def test_rehashed_semantic_mismatches(self):
        _,m,maps,_,_,_=fixture()
        for key in ("albedo","normal","height","material_ids","coverage"):
            bad=copy.deepcopy(m)
            payload=dict(maps)
            with Image.open(BytesIO(maps[key])) as im:
                data=np.array(im)
            if key=="albedo":
                data[4,5,3]=0
            elif key=="normal":
                data[5,5,:3]=[128,128,128]
            elif key=="height":
                data=data.astype(np.uint16)
                data[0,0]=42
            elif key=="material_ids":
                data[5,5]=2
            else:
                data[0,0]=255
            payload[key]=encode(data)
            bad["channels"][key].update(bytes=len(payload[key]),sha256=digest(payload[key]))
            with self.subTest(key=key),self.assertRaises(ValueError):
                integrity.validate(bad,payload)

    def test_bad_semantic_legend_and_bbox(self):
        _,m,maps,_,_,_=fixture()
        for changes in ({"alpha_bbox":[0,0,1,1]},
                        {"parts":[{"id":"part","code":1,"material_code":2}]},
                        {"mask_groups":{"clothing":{"a":[1],"b":[1]}}}):
            with self.subTest(changes=changes),self.assertRaises(ValueError):
                integrity.validate(dict(m,**changes),maps)
