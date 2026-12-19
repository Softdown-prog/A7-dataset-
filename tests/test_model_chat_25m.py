"""The opt-in NPZ loader must never replace the legacy checkpoint silently."""
import hashlib
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from a7_dataset.model_chat import (
    LEGACY_FORMAT, NPZ25_FORMAT, ModelChat, load_npz25,
)


class ModelChat25Test(unittest.TestCase):
    def test_environment_format_is_explicit(self):
        env = {"A7_CHAT_CHECKPOINT": "/weights/model", "A7_CHAT_CHECKPOINT_PIN": "a" * 64}
        with patch.dict(os.environ, env, clear=True):
            self.assertEqual(ModelChat.from_environment().checkpoint_format, LEGACY_FORMAT)
            os.environ["A7_CHAT_CHECKPOINT_FORMAT"] = NPZ25_FORMAT
            self.assertEqual(ModelChat.from_environment().checkpoint_format, NPZ25_FORMAT)
            os.environ["A7_CHAT_CHECKPOINT_FORMAT"] = "unknown"
            self.assertIsNone(ModelChat.from_environment())

    def test_verifies_file_before_loading_and_rewinds(self):
        artifact = b"small fixture for a pinned export"
        model = object()
        def read_export(file):
            self.assertEqual(file.read(), artifact)
            return model
        loader = Mock(side_effect=read_export)
        name = "tools.a7_code_learning.twenty_five_million"
        with tempfile.TemporaryDirectory() as directory, patch.dict(
                sys.modules, {name: SimpleNamespace(load=loader)}):
            path = Path(directory) / "weights.npz"
            path.write_bytes(artifact)
            with self.assertRaisesRegex(ValueError, "pin mismatch"):
                load_npz25(path, "0" * 64)
            loader.assert_not_called()
            with patch("a7_dataset.model_chat.MAX_NPZ_BYTES", 1):
                with self.assertRaisesRegex(ValueError, "size"):
                    load_npz25(path, hashlib.sha256(artifact).hexdigest())
            loader.assert_not_called()
            loaded = load_npz25(path, hashlib.sha256(artifact).hexdigest())
            self.assertIs(loaded.model, model)
            self.assertIsNone(loaded.step)
            loader.assert_called_once()

    def test_npz_reuses_single_model_without_legacy_fallback(self):
        model = object()
        legacy = Mock()
        complete = Mock(return_value=SimpleNamespace(
            text="hello", stop_reason="eos", dropped_context_tokens=0))
        fake = SimpleNamespace(InferenceLimits=Mock(), Sampling=Mock(),
                               complete=complete, load_model=legacy)
        module = "tools.a7_code_learning.forge_lm_inference"
        with patch.dict(sys.modules, {module: fake}), patch(
            "a7_dataset.model_chat.load_npz25",
            return_value=SimpleNamespace(model=model, step=None),
        ) as load, patch("a7_dataset.model_chat.monotonic", side_effect=[1, 1, 4, 4]):
            chat = ModelChat("/weights/model", "a" * 64, NPZ25_FORMAT)
            self.assertIsNone(chat.reply("Python: dobre x.")["step"])
            self.assertEqual(chat.reply("Oi!")["text"], "hello")
        load.assert_called_once_with("/weights/model", "a" * 64)
        legacy.assert_not_called()
        self.assertTrue(all(c.args[0] is model for c in complete.call_args_list))


if __name__ == "__main__":
    unittest.main()
