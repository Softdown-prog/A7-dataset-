"""Test workflow routing without Docker, real runner or production data."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

SCRIPT=Path(__file__).resolve().parents[1]/"scripts"/"vps-manager.sh"

class VpsManagerTests(unittest.TestCase):
    def test_commands_and_read_only_catalog(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            bin_dir=root/"bin"
            bin_dir.mkdir()
            log=root/"calls"
            docker=bin_dir/"docker"
            docker.write_text('#!/bin/sh\nprintf "%s\\n" "$@" >> "$MOCK_LOG"\n')
            docker.chmod(0o755)
            lib=root/"library"
            env={**os.environ,"PATH":str(bin_dir)+os.pathsep+os.environ["PATH"],
                 "MOCK_LOG":str(log),"A7_DATASET_LIBRARY_DIR":str(lib),
                 "GITHUB_SHA":"a"*40,"DATASET_ID":"dataset-1",
                 "DATASET_PROFILE":"anatomy-v1","DATASET_COUNT":"10",
                 "RECIPES_ONLY":"true","DATASET_MATERIALS":"false",
                 "TRAINING_ID":"run-1","EPOCHS":"40","THREADS":"",
                 "GITHUB_STEP_SUMMARY":""}
            def run(op,**extra):
                return subprocess.run(["bash",str(SCRIPT),op],env={**env,**extra},
                                      cwd=root,capture_output=True,text=True)
            result=run("list")
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertEqual(json.loads(result.stdout)["datasets"],[])
            self.assertFalse(lib.exists())
            self.assertFalse(log.exists())
            result=run("generate")
            self.assertEqual(result.returncode,0,result.stderr)
            args=log.read_text().splitlines()
            self.assertIn("generator",args)
            self.assertIn("generate",args)
            self.assertIn("--count",args)
            self.assertIn("--recipes-only",args)
            self.assertNotIn("train",args)
            self.assertNotIn("--train-count",args)
            log.unlink()
            result=run("train")
            self.assertEqual(result.returncode,0,result.stderr)
            args=log.read_text().splitlines()
            self.assertIn("training",args)
            self.assertIn("train",args)
            self.assertIn("40",args)
            self.assertNotIn("generate",args)
            self.assertNotIn("--threads",args)
            log.unlink()
            result=run("list")
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertIn(str(lib)+":/data:ro",log.read_text().splitlines())
            log.unlink()
            result=run("generate",DATASET_PROFILE="objects-diverse-v1",
                       VALIDATION_COUNT="24",TEST_COUNT="24")
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertIn("--train-count",log.read_text().splitlines())
            log.unlink()
            self.assertNotEqual(run("generate",DATASET_PROFILE="unsupported").returncode,0)
            self.assertFalse(log.exists())
