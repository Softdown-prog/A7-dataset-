"""Streaming visual diagnostics for RGBA8 animation; never art approval."""
import hashlib
import statistics

import numpy as np


class Quality:
    def __init__(self, loop):
        if type(loop) is not bool:
            raise ValueError("expected loop flag")
        self.loop = loop
        self.shape = None
        self.first = self.previous = None
        self.frames = []
        self.transitions = []
        self.seen = set()

    @staticmethod
    def visual(pixels):
        # Exact integer premultiplication, ignoring hidden RGB at alpha zero.
        a = pixels[..., 3].astype(np.uint16)
        value = np.empty(pixels.shape, dtype=np.uint16)
        value[..., :3] = pixels[..., :3].astype(np.uint16) * a[..., None]
        value[..., 3] = a * 255
        return value

    @staticmethod
    def delta(a, b):
        union = (a[..., 3] > 0) | (b[..., 3] > 0)
        if not union.any():
            return 0.0
        return float(np.abs(a[union].astype(np.int32) - b[union]).mean() / 65025)

    def add(self, pixels):
        if (not isinstance(pixels, np.ndarray) or pixels.dtype != np.uint8
                or pixels.ndim != 3 or pixels.shape[2] != 4
                or not all(16 <= n <= 512 for n in pixels.shape[:2])
                or len(self.frames) >= 32):
            raise ValueError("expected native RGBA8 frame within budget")
        if self.shape is None:
            self.shape = pixels.shape
        if pixels.shape != self.shape:
            raise ValueError("frame dimensions changed")
        visual = self.visual(pixels)
        alpha = pixels[..., 3]
        mask = alpha > 0
        ys, xs = np.nonzero(mask)
        key = hashlib.sha256(visual.astype("<u2", copy=False).tobytes()).hexdigest()
        duplicate = key in self.seen
        self.seen.add(key)
        self.frames.append({"frame": len(self.frames), "visual_sha256": key,
                            "duplicate": duplicate, "blank": not bool(len(xs)),
                            "alpha_mass": float(alpha.sum(dtype=np.uint64) / 255),
                            "bbox": [int(xs.min()), int(ys.min()), int(xs.max())+1,
                                     int(ys.max())+1] if len(xs) else None,
                            "edge_contact": bool(mask[0].any() or mask[-1].any()
                                                 or mask[:, 0].any() or mask[:, -1].any())})
        if self.first is None:
            self.first = visual
        if self.previous is not None:
            self.transitions.append(self.delta(self.previous, visual))
        self.previous = visual

    def report(self):
        if len(self.frames) < 4:
            raise ValueError("expected at least four frames")
        median = float(statistics.median(self.transitions))
        seam = self.delta(self.previous, self.first) if self.loop else None
        ratio = seam / median if seam is not None and median > 0 else None
        return {"frame_count": len(self.frames), "size": [self.shape[1], self.shape[0]],
                "unique_visual_frames": len(self.seen), "frames": self.frames.copy(),
                "adjacent_delta": self.transitions.copy(), "median_adjacent_delta": median,
                "max_adjacent_delta": max(self.transitions), "loop_seam_delta": seam,
                "loop_seam_over_median": ratio,
                "blank_frames": [f["frame"] for f in self.frames if f["blank"]],
                "edge_contact_frames": [f["frame"] for f in self.frames if f["edge_contact"]],
                "duplicate_frames": [f["frame"] for f in self.frames if f["duplicate"]]}
