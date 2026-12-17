"""Opt-in, inference-only bridge to one operator-pinned A7 checkpoint."""
import os
import re
from threading import Lock
from time import monotonic


class ChatUnavailable(RuntimeError):
    pass


class ChatBusy(RuntimeError):
    pass


class ModelChat:
    def __init__(self, checkpoint, pin):
        self.checkpoint = checkpoint
        self.pin = pin
        self._lock = Lock()
        self._loaded = None
        self._next_request = 0.0

    @classmethod
    def from_environment(cls):
        path = os.environ.get("A7_CHAT_CHECKPOINT", "")
        pin = os.environ.get("A7_CHAT_CHECKPOINT_PIN", "")
        return cls(path, pin) if path.startswith("/") and re.fullmatch(r"[a-f0-9]{64}", pin) else None

    def reply(self, prompt):
        if not self._lock.acquire(blocking=False):
            raise ChatBusy from None
        if monotonic() < self._next_request:
            self._lock.release()
            raise ChatBusy from None
        try:
            from tools.a7_code_learning.forge_lm_inference import InferenceLimits, Sampling, complete, load_model
            if self._loaded is None:
                self._loaded = load_model(self.checkpoint, self.pin, limits=InferenceLimits(
                    max_parameters=2_200_000, max_checkpoint_mib=256, max_work_elements=16_777_216))
            result = complete(self._loaded.model, prompt, sampling=Sampling(temperature=0),
                              max_new_tokens=64, context_policy="sliding")
            return dict(text=result.text, stop_reason=result.stop_reason,
                        step=self._loaded.step, dropped_context_tokens=result.dropped_context_tokens)
        except (ImportError, OSError, ValueError, TypeError, KeyError, ArithmeticError) as exc:
            raise ChatUnavailable from exc
        finally:
            self._next_request = monotonic() + 2.0
            self._lock.release()
