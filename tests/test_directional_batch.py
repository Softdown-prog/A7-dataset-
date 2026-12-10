"""Synthetic contract fixtures only, not genuine four-view artwork."""
from copy import deepcopy
from io import BytesIO
import json
from pathlib import Path
import tempfile
import unittest
from PIL import Image,ImageDraw
from a7_dataset import directional_batch as b
from a7_dataset.anatomy import generate_recipe
from a7_dataset.anatomy_rig import extract_rig
from a7_dataset.character_appearance import appearance
from a7_dataset.batch import digest,json_bytes

def job(family,cid):
    body=generate_recipe(family,729,96)
    rig=extract_rig(body)
    style=appearance(body)
    views={}
    for i,d in enumerate(b.DIRECTIONS):
        r=deepcopy(rig)
        r["bones"][0]["radii"][0]*=1-.03*i
        views[d]={"rig":r,"rigSha256":digest(json_bytes(r)),
                  "pose":{"schema":"A7_ANATOMY_POSE_V1","rotations":{}},
                  "appearance":style,"outfit":{"schema":"A7_CHARACTER_OUTFIT_V1","wardrobe":{},"equipment":[]}}
    return {"contract":b.JOB,"characterId":cid,"canvas":96,"anchor":[48,88],"views":views}

def png(im):
    stream=BytesIO()
    im.save(stream,format="PNG")
    return stream.getvalue()

def fake_render(j,folder,mirror=False):
    folder.mkdir()
    n=j["canvas"]
    sheet=Image.new("RGBA",(n,4*n))
    rows={}
    flags={k:False for k in ("targetUsed","trainingEligible","artApproved","runtimePromotion")}
    for i,d in enumerate(b.DIRECTIONS):
        v=j["views"][d]
        im=Image.new("RGBA",(n,n))
        draw=ImageDraw.Draw(im)
        color=(30+ord(j["characterId"][0]),70,80,255)
        draw.rectangle((20,15,45+(0 if mirror else i),70),fill=color)
        raw=png(im)
        receipt={"contract":"A7_CHARACTER_OUTFIT_HANDOFF_V1","status":"review_required",
                 "geometryPreserved":True,"rigSha256":v["rigSha256"],"outfitSha256":digest(json_bytes(v["outfit"])),
                 "candidatePngSha256":digest(raw),**flags}
        receipt["resultSha256"]=b.semantic_hash(receipt)
        sub=folder/d
        sub.mkdir()
        (sub/"view.png").write_bytes(raw)
        (sub/"outfit-handoff.json").write_bytes(json_bytes(receipt))
        rows[d]={"status":"review_required","reason":None,"authoringSha256":digest(json_bytes(v)),
                 "outfitHandoffSha256":receipt["resultSha256"],"rgbaSha256":digest(im.tobytes()),
                 "bounds":list(im.getchannel("A").getbbox())}
        sheet.paste(im,(0,i*n))
    raw=png(sheet)
    (folder/"spritesheet.png").write_bytes(raw)
    report={"contract":b.RESULT,"jobSha256":b.semantic_hash(j),"characterId":j["characterId"],
            "canvas":n,"anchor":j["anchor"],"directionOrder":list(b.DIRECTIONS),"views":rows,
            "status":"review_required","validViews":4,"collisions":[],"projectionMode":"independently_authored_2d",
            "neuralMultiView":False,"mirroringUsedForGeneration":False,"sheetSha256":digest(raw),
            "sheetLayout":[{"direction":d,"frame":[0,i*n,n,n],"anchor":j["anchor"]} for i,d in enumerate(b.DIRECTIONS)],**flags}
    report["resultSha256"]=b.semantic_hash(report)
    (folder/"views.json").write_bytes(json_bytes(report))

class DirectionalTests(unittest.TestCase):
    def test_grouping_and_hashes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            manifest=root/"jobs.jsonl"
            jobs=[job("balanced","a"),job("compact","b"),job("long_limbed","c")]
            manifest.write_bytes(b"".join(json_bytes(j)+b"\n" for j in jobs))
            result=b.build(manifest,root/"batch",fake_render)
            self.assertEqual(result["views"],12)
            self.assertTrue(result["all_splits_present"])
            self.assertFalse(result["training_approved"])
            for split,j in zip(("train","validation","test"),jobs):
                data=(root/"batch"/(split+".jsonl")).read_bytes()
                self.assertEqual(digest(data),result["splits"][split]["sha256"])
                row=json.loads(data)
                self.assertEqual(row["target"],j)
                self.assertEqual(set(row["target"]["views"]),set(b.DIRECTIONS))
                self.assertEqual(len(row["assets"]),5)
                for a in row["assets"].values():
                    self.assertEqual(digest((root/"batch"/a["path"]).read_bytes()),a["sha256"])
            with self.assertRaises(FileExistsError):
                b.build(manifest,root/"batch",fake_render)
    def test_repeat_geometry_and_invalid_render(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            j=job("balanced","a")
            repeated=deepcopy(j)
            repeated["views"]["east"]=deepcopy(repeated["views"]["south"])
            with self.assertRaisesRegex(ValueError,"repeated directional geometry"):
                b.inspect_job(repeated)
            manifest=root/"jobs.jsonl"
            manifest.write_bytes(json_bytes(j)+b"\n")
            with self.assertRaisesRegex(ValueError,"duplicate or mirrored"):
                b.build(manifest,root/"bad",lambda j,p:fake_render(j,p,True))
            self.assertFalse((root/"bad").exists())
            def corrupt(j,p):
                fake_render(j,p)
                (p/"east/view.png").write_bytes((p/"south/view.png").read_bytes())
            with self.assertRaises(ValueError):
                b.build(manifest,root/"bad",corrupt)
            self.assertFalse((root/"bad").exists())
            r=b.build(manifest,root/"recipes",fake_render,recipes_only=True)
            self.assertFalse(r["all_splits_present"])
            self.assertFalse((root/"recipes/characters").exists())
