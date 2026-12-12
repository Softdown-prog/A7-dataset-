from io import BytesIO
import json
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile

from PIL import Image

from a7_dataset.batch import digest, json_bytes
from a7_dataset.volume_engine import volume_animation_passes as passes
from a7_dataset.volume_engine import volume_pass_atlas as atlas
from a7_dataset.volume_engine import volume_animation_bundle as bundle
from test_volume_animation_preview import fixture


class AnimationBundleTests(unittest.TestCase):
    def test_real_paged_archive_and_integrity(self):
        recipe,clip=fixture()
        clip["frameCount"]=5
        spec={"contract":"A7_VOLUME_MASK_SPEC_V1","slots":{"body":["base"],"equipment":["arm"]}}
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            passes.export(recipe,clip,root/"frames",32,mask_spec=spec)
            src=root/"atlas"
            a=atlas.export(root/"frames",src,max_edge=128)
            out=root/"asset.zip"
            result=bundle.export(src,out)
            self.assertEqual(result["archive"],{"bytes":out.stat().st_size,
                                                "sha256":digest(out.read_bytes())})
            m=bundle.verify(out)
            self.assertEqual(m,result["manifest"])
            self.assertEqual(m["page_count"],2)
            self.assertFalse(m["runtime_promotion"])
            with ZipFile(out) as z:
                self.assertEqual(set(z.namelist()),set(m["files"])|{"bundle.json"})
                self.assertEqual(z.read("rig.json"),json_bytes(recipe["rig"]))
                self.assertEqual(z.read("mask_spec.json"),json_bytes(spec))
                for p in a["pages"]:
                    for key,v in p["images"].items():
                        raw=z.read(v["path"])
                        self.assertEqual(raw,(src/v["path"]).read_bytes())
                        self.assertEqual(digest(raw),v["sha256"])
                        if key=="camera_depth":
                            self.assertEqual(tuple(raw[24:26]),(16,0))
                            with Image.open(BytesIO(raw)) as im:
                                self.assertEqual(im.size,tuple(p["size"]))
                self.assertEqual(json.loads(z.read("atlas.json")),a)
            # Simulate internally rehashed archives: cryptographic integrity
            # alone must not let contradictory frame layout or timing pass.
            with ZipFile(out) as z:
                original={name:z.read(name) for name in z.namelist()}
            for change in ("rect","duplicate","timing","source_direction","depth"):
                payloads=dict(original)
                altered=json.loads(payloads["atlas.json"])
                source=json.loads(payloads["source-animation.json"])
                if change=="rect":
                    altered["frames"][0]["rect"][0]+=1
                elif change=="duplicate":
                    altered["frames"][0]=altered["frames"][1]
                elif change=="timing":
                    source["frame_duration_ms"]+=10
                elif change=="source_direction":
                    source["directions"]["extra"]=[]
                else:
                    source["depth_range"]=[0,0]
                    altered["shared"]["camera_depth"]["range"]=[0,0]
                payloads["source-animation.json"]=json_bytes(source)
                altered["source_sha256"]=digest(payloads["source-animation.json"])
                payloads["atlas.json"]=json_bytes(altered)
                receipt=json.loads(payloads["bundle.json"])
                for name in ("atlas.json","source-animation.json"):
                    receipt["files"][name]=bundle.receipt(payloads[name])
                receipt["atlas_sha256"]=digest(payloads["atlas.json"])
                receipt["source_sha256"]=digest(payloads["source-animation.json"])
                payloads["bundle.json"]=json_bytes(receipt)
                bad=root/(change+".zip")
                with ZipFile(bad,"w") as z:
                    for name,raw in payloads.items():
                        z.writestr(name,raw)
                with self.subTest(change=change),self.assertRaises(ValueError):
                    bundle.verify(bad)
            other=root/"repeat.zip"
            bundle.export(src,other)
            self.assertEqual(out.read_bytes(),other.read_bytes())
            with self.assertRaises(FileExistsError):
                bundle.export(src,out)
            changed=src/"page-00"/"normal.png"
            changed.write_bytes(changed.read_bytes()+b"x")
            with self.assertRaises(ValueError):
                bundle.export(src,root/"bad.zip")
            self.assertFalse((root/"bad.zip").exists())
            self.assertFalse(list(root.glob(".a7-animation-bundle-*")))

    def test_reject_missing_or_extra_zip_members(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"bad.zip"
            with ZipFile(path,"w") as z:
                z.writestr("bundle.json",json_bytes({"schema":bundle.SCHEMA,
                           **atlas.FLAGS,"files":{}}))
                z.writestr("../outside.png",b"untrusted")
            with self.assertRaises(ValueError):
                bundle.verify(path)
