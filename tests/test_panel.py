import base64
import json
import tempfile
import os
import sqlite3
import unittest
from pathlib import Path
from io import BytesIO
from PIL import Image
from a7_dataset import panel,job_queue
from a7_dataset.batch import digest

class PanelTests(unittest.TestCase):
    def test_presets_and_preview(self):
        for profile,family in (("extended","ellipsoid"),("objects-v2","sword"),("anatomy-v1","balanced")):
            result=panel.route(".", "POST","/api/v1/preset",{"profile":profile,"family":family,"seed":729,"size":96})
            self.assertEqual(result["status"],"review_required")
            self.assertFalse(result["training_approved"])
            self.assertEqual(digest(base64.b64decode(result["image"]["png_base64"])),result["image"]["sha256"])
            self.assertEqual(panel.preview({"recipe":result["recipe"]})["recipe_sha256"],result["recipe_sha256"])
        with self.assertRaises(ValueError):
            panel.preset({"profile":"anatomy-v1","family":"long_limbed","seed":729,"size":96})
        with self.assertRaises(ValueError):
            panel.strict_json(b'{"a":1,"a":2}')
    def test_composed_preview_exports_aligned_visible_part_masks(self):
        def pixels(png, mode):
            raw=base64.b64decode(png["png_base64"],validate=True)
            self.assertEqual(digest(raw),png["sha256"])
            img=Image.open(BytesIO(raw))
            self.assertEqual(img.size,(96,96))
            return img.convert(mode).tobytes()

        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"library"
            token="local-test-token-1234567890"
            client=panel.create_app(root,token).test_client()
            headers={"Authorization":"Bearer "+token}
            config={"profile":"objects-v2","family":"sword","seed":729,"size":96}
            response=client.post("/api/v1/preset",headers=headers,json=config)
            self.assertEqual(response.status_code,200)
            result=response.json
            self.assertFalse(result["training_approved"])
            self.assertFalse(result["art_approved"])
            labels=pixels(result["maps"]["parts"],"L")
            rgba=pixels(result["image"],"RGBA")
            self.assertEqual(pixels(result["maps"]["mask"],"L"),rgba[3::4])
            for i,part in enumerate(result["recipe"]["parts"],1):
                with self.subTest(part=part["id"]):
                    mask=pixels(result["maps"][f"part-{i}"],"L")
                    self.assertIn(255,mask)
                    self.assertEqual(mask,bytes(255 if n==i else 0 for n in labels))
            self.assertEqual(client.post("/api/v1/preview",headers=headers,
                json={"recipe":result["recipe"]}).json,result)
            recipe=result["recipe"]
            recipe["parts"][-1]["primitive"]["center"]=[.8,-.7]
            self.assertEqual(client.post("/api/v1/preview",headers=headers,
                json={"recipe":recipe}).status_code,400)
            self.assertFalse(root.exists())
            html=client.get("/").data
            self.assertIn(b'id="downloadPng"',html)
            self.assertIn(b'id="downloadPackage"',html)

    def test_http_auth_and_explicit_job(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"library"
            token="local-test-token-1234567890"
            app=panel.create_app(root,token)
            app.testing=True
            client=app.test_client()
            headers={"Authorization":"Bearer "+token}
            self.assertEqual(client.get("/api/v1/catalog").status_code,401)
            self.assertEqual(client.get("/api/v1/jobs",headers=headers).json,[])
            self.assertFalse(root.exists())
            self.assertEqual(client.post("/api/v1/jobs",headers=headers,
                json={"id":"j","request":{"operation":"generate","parameters":
                    {"name":"a","kind":"anatomy","size":64,"count":5,"recipes_only":True}}}).status_code,200)
            self.assertEqual(job_queue.get(root,"j")["status"],"queued")
            self.assertFalse((root/"datasets").exists())
            self.assertEqual(client.post("/api/v1/run-next",headers=headers,json={}).status_code,400)
            self.assertEqual(client.post("/api/v1/run-next",headers=headers,json={"confirm":True}).json["status"],"completed")
            self.assertEqual(len(client.get("/api/v1/catalog",headers=headers).json["datasets"]),1)
            self.assertEqual(client.post("/api/v1/jobs",headers={**headers,"Origin":"https://other.example"},json={}).status_code,403)
            self.assertEqual(client.post("/api/v1/preview",headers=headers,content_type="application/json",data=b'{"recipe":{},"recipe":{}}').status_code,400)
            self.assertEqual(client.post("/api/v1/preview",headers=headers,content_type="application/json",data=b"x"*(panel.MAX_REQUEST+1)).status_code,413)
            self.assertEqual(client.get("/api/v1/missing",headers=headers).status_code,404)
            self.assertEqual(client.get("/api/v1/jobs/j",headers=headers).json["status"],"completed")
            html=client.get("/")
            self.assertIn(b"A7 Dataset Forge",html.data)
            self.assertNotIn(token.encode(),html.data)
            self.assertIn("frame-ancestors 'none'",html.headers["Content-Security-Policy"])
            self.assertEqual(client.get("/app.js").status_code,200)
            self.assertEqual(client.get("/style.css").status_code,200)
            self.assertEqual(client.get("/panel_templates/base.html").status_code,404)

    def test_foundation_studio_controls_and_mount_prefix(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"library"
            token="local-test-token-1234567890"
            client=panel.create_app(root,token).test_client()
            page=client.get("/",environ_overrides={"SCRIPT_NAME":"/dataset-forge"})
            self.assertEqual(page.status_code,200)
            for id_ in ("foundationInputs","foundationFamily","foundationParameters",
                        "foundationAdd","foundationReplace","foundationLayers",
                        "foundationBack","foundationFront","foundationDuplicate","foundationRemove",
                        "foundationApply","foundationRender","foundationImport","foundationImage",
                        "foundationDownloadPNG","foundationDownloadJSON",
                        "foundationTransformFields","foundationTransformOp","foundationTransformParams",
                        "foundationTransformApply","foundationTransformReset","foundationTransformMatrix",
                        "foundationTransformInfo","foundationTransformHelp",
                        "foundationRegionFields","foundationRegionOp","foundationRegionBase",
                        "foundationRegionX","foundationRegionY","foundationRegionXX","foundationRegionYY",
                        "foundationRegionApply","foundationRegionReset","foundationRegionInfo","foundationRegionHelp",
                        "foundationBooleanFields","foundationBooleanOp","foundationBooleanSource",
                        "foundationBooleanNew","foundationBooleanFamily","foundationBooleanParams",
                        "foundationBooleanApply","foundationBooleanReset","foundationBooleanHelp","foundationBooleanInfo",
                        "foundationExtrusionFields","foundationExtrusionRender","foundationExtrusionDepth",
                        "foundationExtrusionBevelField","foundationExtrusionBevel","foundationExtrusionBevelHelp",
                        "foundationExtrusionBevelSegmentsField","foundationExtrusionBevelSegments","foundationExtrusionBevelProfileHint",
                        "foundationExtrusionSmoothNormalsField","foundationExtrusionSmoothNormals",
                        "foundationExtrusionSegments","foundationExtrusionColor","foundationExtrusionElevation",
                        "foundationExtrusionSpan","foundationExtrusionTX","foundationExtrusionTY","foundationExtrusionTZ",
                        "foundationExtrusionSize","foundationExtrusionSS","foundationExtrusionImage",
                        "foundationExtrusionPNG","foundationExtrusionJSON","foundationExtrusionReplay",
                        "foundationExtrusionRegion","foundationExtrusionMeshField","foundationExtrusionMeshResolution",
                        "foundationAssemblyFields","foundationAssemblyParts","foundationAssemblyAdd",
                        "foundationAssemblyReplace","foundationAssemblyDepthCenter","foundationAssemblyThickness",
                        "foundationAssemblyBevelField","foundationAssemblyBevel","foundationAssemblyBevelHelp",
                        "foundationAssemblyBevelSegmentsField","foundationAssemblyBevelSegments","foundationAssemblyBevelProfileHint",
                        "foundationAssemblySmoothNormalsField","foundationAssemblySmoothNormals",
                        "foundationAssemblyColor","foundationAssemblyApply","foundationAssemblyRemove",
                        "foundationAssemblyClear","foundationAssemblyRender","foundationAssemblyImage",
                        "foundationAssemblyPNG","foundationAssemblyJSON","foundationAssemblyReplay",
                        "foundationAssemblySaveLocal","foundationAssemblyRestore","foundationAssemblySaveFile",
                        "foundationAssemblyImportFile","foundationAssemblyImportText","foundationAssemblyImport",
                        "foundationAssemblyLightFields","foundationAssemblyLightEnabled","foundationAssemblyLightControls",
                        "foundationAssemblyLightApply","foundationAssemblyMaterialFields","foundationAssemblyMaterialEnabled",
                        "foundationAssemblyMaterialControls","foundationAssemblyMaterialApply",
                        "foundationAppearanceCompare","foundationAppearanceComparison","foundationAppearanceBefore",
                        "foundationAppearanceAfter","foundationAppearanceMetrics","foundationAppearanceReport",
                        "foundationAssemblyLightPreset","foundationAssemblyLightPresetApply",
                        "foundationAssemblyMaterialPreset","foundationAssemblyMaterialPresetApply",
                        "foundationAssemblyLibraryFields","foundationAssemblyLibraryKind",
                        "foundationAssemblyLibraryName","foundationAssemblyLibraryEntries","foundationAssemblyLibrarySave",
                        "foundationAssemblyLibraryApply","foundationAssemblyLibraryDelete","foundationAssemblyLibraryExport",
                        "foundationAssemblyLibraryImport","foundationAssemblyLibraryStatus"):
                self.assertEqual(page.data.count(('id="'+id_+'"').encode()),1)
            self.assertIn(b'/dataset-forge/api/v1/',page.data)
            self.assertNotIn(token.encode(),page.data)
            script=client.get("/app.js")
            self.assertEqual(script.status_code,200)
            self.assertIn(b'foundationConfigure(caps.geometry_authoring,caps.foundation_composition,caps.foundation_extrusion_preview,caps.foundation_assembly)',script.data)
            self.assertIn(b'api("foundation-composition-preview",recipe)',script.data)
            self.assertIn(b'kernel:"layer_transform"',script.data)
            self.assertIn(b'part.transform=foundationClone(result.matrix)',script.data)
            self.assertIn(b'delete part.transform;',script.data)
            self.assertIn(b'kernel:"layer_region"',script.data)
            self.assertIn(b'p.region=foundationClone(region)',script.data)
            self.assertIn(b'delete p.region;',script.data)
            self.assertIn(b'kernel:"layer_shape_boolean"',script.data)
            self.assertIn(b'p.shape_boolean=foundationClone(spec)',script.data)
            self.assertIn(b'delete p.shape_boolean;',script.data)
            self.assertIn(b'api("foundation-extrusion-preview",request)',script.data)
            self.assertIn(b'function foundationExtrusionEligible(p,cap)',script.data)
            self.assertIn(b'if(p.region)source.region=foundationClone(p.region)',script.data)
            self.assertIn(b'cap?.geo?.supportsExactRectangularRegions===true',script.data)
            self.assertIn(b'geo?.supportsSampledShapeBooleans!==true',script.data)
            self.assertIn(b'source.shape_boolean=foundationClone(p.shape_boolean)',script.data)
            self.assertIn(b'source.mesh_resolution=resolution',script.data)
            self.assertIn(b'api("foundation-assembly-preview",request)',script.data)
            self.assertIn(b'parts:foundationClone(foundationAssemblyParts)',script.data)
            self.assertIn(b'function foundationAssemblyBudget(parts)',script.data)
            self.assertIn(b'function foundationBevelRead(raw,thickness)',script.data)
            self.assertIn(b'foundationBevelReceipt(n,r.metrics,s)',script.data)
            self.assertIn(b'foundationBevelProfileSet(source,foundationBevelRead(field.value,thickness)',script.data)
            self.assertIn(b'function foundationBevelTriangleBound(source)',script.data)
            self.assertIn(b'function foundationRoundedBevelSupported(cap)',script.data)
            self.assertIn(b'function foundationSmoothNormalsSupported(cap)',script.data)
            self.assertIn(b'localStorage.setItem(key,raw)',script.data)
            self.assertIn(b'foundationAssemblyCommitImport(request,result)',script.data)
            self.assertIn(b'function foundationAssemblyStorageKey()',script.data)
            self.assertIn(b'function assemblyAppearanceRead(raw,spec)',script.data)
            self.assertIn(b'function assemblyReliefSupported(cap)',script.data)
            self.assertIn(b'function assemblyAppearanceCompatible(cap,parts,lighting)',script.data)
            self.assertIn(b'request.source.lighting=foundationClone(assemblyLighting)',script.data)
            self.assertIn(b'else p.material_profile=value',script.data)
            self.assertIn(b'api("foundation-appearance-comparison",request)',script.data)
            self.assertIn(b'function assemblyPresetApply(kind)',script.data)
            self.assertIn(b'foundationClone(preset.values)',script.data)
            self.assertIn(b'A7_FOUNDATION_APPEARANCE_LIBRARY_V1',script.data)
            self.assertIn(b'function assemblyLibraryValidate(data,cap)',script.data)
            self.assertIn(b'assemblyLibraryWrite(data)',script.data)
            self.assertIn(b'id="foundationTransformFields" class="volume-inputs" disabled',page.data)
            self.assertFalse(root.exists())

    def test_volume_animation_controls_and_mount_prefix(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"library"
            token="local-test-token-1234567890"
            client=panel.create_app(root,token).test_client()
            page=client.get("/",environ_overrides={"SCRIPT_NAME":"/dataset-forge"})
            self.assertEqual(page.status_code,200)
            for id_ in ("volumeForm","volumeInputs","volumeRecipeFile","volumeRecipe",
                        "volumeClipsFile","volumeClips","volumeClip","volumeSize",
                        "volumeUseMasks","volumeMaskFile","volumeMaskSpec","volumeRender",
                        "volumeStatus","volumeResult","volumeOverview","volumeManifest",
                        "volumeAtlasScroll","volumeAtlas","volumeInspector","volumeViewDirection",
                        "volumeViewFrame","volumePreviousFrame","volumeNextFrame","volumeFrameCanvas",
                        "volumeFrameInfo","volumeInspectStatus","volumeFileSizes","volumeDownloadAtlas",
                        "volumeDownloadGif","volumeDownloadZip","volumeDownloadManifest"):
                with self.subTest(id=id_):
                    self.assertEqual(page.data.count(('id="'+id_+'"').encode()),1)
            self.assertIn(b'/dataset-forge/api/v1/',page.data)
            self.assertIn(b'/dataset-forge/app.js',page.data)
            self.assertIn(b'id="volumeRender" type="submit" disabled',page.data)
            self.assertNotIn(token.encode(),page.data)
            self.assertIn("img-src 'self' data:",page.headers["Content-Security-Policy"])
            script=client.get("/app.js")
            self.assertEqual(script.status_code,200)
            self.assertIn(b'api("volume-animation-preview",request)',script.data)
            self.assertIn(b'data:image/gif;base64,',script.data)
            self.assertIn(b'data:image/png;base64,',script.data)
            self.assertIn(b'ctx.drawImage(atlas,(frame-1)*m.size,row*m.size',script.data)
            self.assertIn(b'downloadBlob(volumeArtifactBlob(payload)',script.data)
            for id_ in ("volumeDownloadAtlas","volumeDownloadGif","volumeDownloadZip","volumeDownloadManifest"):
                self.assertIn(('id="'+id_+'" type="button" disabled').encode(),page.data)
            self.assertFalse(root.exists())

    def test_volume_comparison_controls_and_mount_prefix(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"library"
            token="local-test-token-1234567890"
            client=panel.create_app(root,token).test_client()
            page=client.get("/",environ_overrides={"SCRIPT_NAME":"/dataset-forge"})
            self.assertEqual(page.status_code,200)
            ids=("compareForm","compareInputs","compareCopyBefore","compareCopyAfter",
                 "compareBeforeRecipe","compareBeforeClip","compareAfterRecipe","compareAfterClip",
                 "compareBeforeRecipeFile","compareBeforeClipFile","compareAfterRecipeFile",
                 "compareAfterClipFile","compareSize","compareRender","compareStatus","compareResult",
                 "compareBoard","compareMetrics","compareReport","compareBudget",
                 "compareDownloadBoard","compareDownloadMetrics","compareDownloadZip")
            for id_ in ids:
                with self.subTest(id=id_):
                    self.assertEqual(page.data.count(('id="'+id_+'"').encode()),1)
            self.assertIn(b'/dataset-forge/api/v1/',page.data)
            self.assertNotIn(token.encode(),page.data)
            self.assertIn(b'id="compareRender" type="submit" disabled',page.data)
            for id_ in ids[-3:]:
                self.assertIn(('id="'+id_+'" type="button" disabled').encode(),page.data)
            script=client.get("/app.js")
            self.assertEqual(script.status_code,200)
            self.assertIn(b'compareConfigure(caps.volume_comparison)',script.data)
            self.assertIn(b'api("volume-animation-compare",request)',script.data)
            self.assertIn(b'volumeArtifactBlob(compareData[key])',script.data)
            self.assertFalse(root.exists())

    def test_template_relocation_and_existing_sqlite(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"library"
            token="local-test-token-1234567890"
            job_queue.enqueue(root,"existing",{"operation":"generate","parameters":
                {"name":"a","kind":"anatomy","count":5,"recipes_only":True}})
            db=root/"jobs/queue.sqlite3"
            before=db.read_bytes()
            cwd=os.getcwd()
            try:
                os.chdir(tmp)
                app=panel.create_app(root,token)
                app.testing=True
                client=app.test_client()
                # WSGI SCRIPT_NAME models an authorized mount below a prefix.
                mounted=client.get("/",environ_overrides={"SCRIPT_NAME":"/dataset-forge"})
                self.assertEqual(mounted.status_code,200)
                for needle in (b'/dataset-forge/app.js',b'/dataset-forge/style.css',
                               b'/dataset-forge/api/v1/',b'id="appearancePredict"',b'id="generationProfile"'):
                    self.assertIn(needle,mounted.data)
                self.assertNotIn(b"{%",mounted.data)
                self.assertEqual(client.get("/api/v1/jobs",headers={"Authorization":"Bearer "+token},
                    environ_overrides={"SCRIPT_NAME":"/dataset-forge"}).json[0]["id"],"existing")
                self.assertEqual(db.read_bytes(),before)
                self.assertEqual(job_queue.get(root,"existing")["status"],"queued")
            finally:
                os.chdir(cwd)
            with self.assertRaises(ValueError):
                panel.create_app(root,"short")
