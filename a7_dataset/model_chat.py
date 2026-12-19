"""Opt-in, inference-only bridge to one operator-pinned A7 checkpoint."""
import hashlib
import os
import re
import stat
from types import SimpleNamespace
from zipfile import BadZipFile
from threading import Lock
from time import monotonic


LEGACY_FORMAT = "checkpoint"
NPZ25_FORMAT = "A7_25M_NPZ_V1"
MAX_NPZ_BYTES = 256 * 1024 * 1024


def load_npz25(path, pin):
    from tools.a7_code_learning.twenty_five_million import load

    # Hash and load the same open file from the operator-controlled read-only mount.
    with open(path, "rb") as artifact:
        info = os.fstat(artifact.fileno())
        if not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= MAX_NPZ_BYTES:
            raise ValueError("invalid 25M artifact size or type")
        digest = hashlib.sha256()
        remaining = info.st_size
        while remaining:
            block = artifact.read(min(1024 * 1024, remaining))
            if not block:
                raise ValueError("25M artifact changed during verification")
            digest.update(block)
            remaining -= len(block)
        if artifact.read(1) or digest.hexdigest() != pin:
            raise ValueError("25M artifact pin mismatch")
        artifact.seek(0)
        # Weights-only files do not carry a training step.
        model = load(artifact)
        current = os.fstat(artifact.fileno())
        if (current.st_size, current.st_mtime_ns, current.st_ctime_ns) != (
            info.st_size, info.st_mtime_ns, info.st_ctime_ns
        ):
            raise ValueError("25M artifact changed during loading")
        return SimpleNamespace(model=model, step=None)


class ChatUnavailable(RuntimeError):
    pass


class ChatBusy(RuntimeError):
    pass


class ModelChat:
    def __init__(self, checkpoint, pin, checkpoint_format=LEGACY_FORMAT):
        if checkpoint_format not in (LEGACY_FORMAT, NPZ25_FORMAT):
            raise ValueError("unsupported chat checkpoint format")
        self.checkpoint_format = checkpoint_format
        self.checkpoint = checkpoint
        self.pin = pin
        self._lock = Lock()
        self._loaded = None
        self._next_request = 0.0

    @classmethod
    def from_environment(cls):
        path = os.environ.get("A7_CHAT_CHECKPOINT", "")
        pin = os.environ.get("A7_CHAT_CHECKPOINT_PIN", "")
        checkpoint_format = os.environ.get("A7_CHAT_CHECKPOINT_FORMAT", LEGACY_FORMAT)
        if (path.startswith("/") and re.fullmatch(r"[a-f0-9]{64}", pin)
                and checkpoint_format in (LEGACY_FORMAT, NPZ25_FORMAT)):
            return cls(path, pin, checkpoint_format)
        return None

    def reply(self, prompt):
        if not self._lock.acquire(blocking=False):
            raise ChatBusy from None
        if monotonic() < self._next_request:
            self._lock.release()
            raise ChatBusy from None
        try:
            from tools.a7_code_learning.forge_lm_inference import InferenceLimits, Sampling, complete, load_model
            if self._loaded is None:
                if self.checkpoint_format == NPZ25_FORMAT:
                    self._loaded = load_npz25(self.checkpoint, self.pin)
                else:
                    self._loaded = load_model(self.checkpoint, self.pin, limits=InferenceLimits(
                        max_parameters=2_200_000, max_checkpoint_mib=256, max_work_elements=16_777_216))
            result = complete(self._loaded.model, prompt, sampling=Sampling(temperature=0),
                              max_new_tokens=64, context_policy="sliding")
            return dict(text=result.text, stop_reason=result.stop_reason,
                        step=self._loaded.step, dropped_context_tokens=result.dropped_context_tokens)
        except (ImportError, OSError, ValueError, TypeError, KeyError, ArithmeticError, BadZipFile, EOFError) as exc:
            raise ChatUnavailable from exc
        finally:
            self._next_request = monotonic() + 2.0
            self._lock.release()
