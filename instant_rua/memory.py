"""Cold-start Instant-RUA. One append-only memory per ordered stream.

Take snapshot(session, robot) before any motion. Only after the environment
has verified that this arm solved the episode, call add with the same initial
and its events. No other episode's outcomes, demonstrations or fitted model
are input. choose returns ((plan, points), metadata) for repair.execute
or (None, metadata) to defer to Fast-RUA. The controller may continue with
the language agent from the same physical state on an interrupted transfer.
"""

import json
import os
from copy import deepcopy
from hashlib import sha256
from io import BytesIO
from pathlib import Path

import numpy as np

from . import field, transfer
from .library import _anchors, _features, _program, _project


def _key(instruction):
    return instruction.lower().strip(" .")


def snapshot(session, robot):
    """Cache only live calibrated image and depth features before any action."""
    if session.step:
        raise ValueError("not an initial observation")
    v = session.host.views()["agentview"]
    image, coarse = _features(session.first["agentview"])
    metric = field.raster(v.image, v.depth, v.camera.pose, v.camera.fx, v.robot)
    cv_pose = np.asarray(v.camera.pose) @ np.diag([1.0, -1.0, -1.0, 1.0])
    return {
        "robot": robot,
        "pose": cv_pose,
        "R": image,
        "R0": coarse,
        "F": metric,
        "F0": field.coarse(metric),
    }


def _patches(kind, motion, anchors, obs):
    patches = []
    for i, closing in anchors:
        p = motion[i][1]
        if kind == "R":
            center = _project(obs["pose"], p, 8)
            if center is None:
                return []
            x, y = center
            r = min(11 if closing else 19, x, y, 255 - x, 255 - y)
            patch = obs["R"][y - r : y + r + 1, x - r : x + r + 1].copy()
        else:
            pair = field.crop(obs["F"], p, closing)
            if pair is None:
                if closing:
                    return []
                continue
            center, patch = pair
        patches.append((i, center, closing, patch))
    return patches if any(c for _, _, c, _ in patches) else []


def _compile(events, actions, obs):
    events = list(events)
    motion = _program(events, actions)
    # A later command may have recovered from a blocked motion. Retain every
    # command, re-check step accounting and never mutate the source events.
    metric_only = not motion
    if metric_only:
        retry = [
            dict(e, result=dict(e["result"], blocked=False, jammed=False))
            if e["kind"] == "goto" and not e.get("dry_run")
            else e
            for e in events
        ]
        motion = _program(retry, actions)
    if not motion:
        return None, {}, "unsupported_or_incomplete"
    anchors = _anchors(motion)
    if not anchors:
        return None, {}, "no_anchors"
    views = {}
    for kind in ("F",) if metric_only else ("R", "F"):
        patches = _patches(kind, motion, anchors, obs)
        if patches:
            views[kind] = (obs[kind + "0"].copy(), patches)
    return deepcopy(motion), views, "stored" if views else "no_visible_contact"


def _encode(identifier, key, motion, steps, views):
    desc = {"v": 1, "id": identifier, "key": key, "motion": motion, "steps": steps, "views": {}}
    arrays = {}
    for kind, (base, patches) in views.items():
        arrays[kind] = base
        refs = desc["views"][kind] = []
        for j, (i, pos, grasp, data) in enumerate(patches):
            name = f"{kind}_{j}"
            refs.append((i, pos, grasp, name))
            arrays[name] = data
    raw = json.dumps(desc, separators=(",", ":"), allow_nan=False).encode()
    buf = BytesIO()
    np.savez(buf, index=np.frombuffer(raw, np.uint8), **arrays)
    return buf.getvalue()


def _decode(raw):
    with np.load(BytesIO(raw), allow_pickle=False) as z:
        spec = json.loads(z["index"].tobytes())
        if spec["v"] != 1 or not spec["views"] or not set(spec["views"]) <= {"R", "F"}:
            raise ValueError("unexpected online memory format")
        views = {
            kind: (z[kind], [(i, p, c, z[data]) for i, p, c, data in refs])
            for kind, refs in spec["views"].items()
        }
    return spec["id"], spec["key"], spec["motion"], spec["steps"], views


class Memory:
    """Append-only. No existing file may silently seed a fresh comparison."""

    def __init__(self, directory=None):
        self.directory = None
        self.ids, self.digests = [], []
        self.last_add = {}
        self._rows = {}
        if directory is not None:
            path = Path(directory)
            path.mkdir(parents=True, exist_ok=True)
            if any(path.iterdir()):
                raise FileExistsError(f"nonempty stream directory: {path}")
            self.directory = path

    def __len__(self):
        return len(self.ids)

    def _insert(self, identifier, key, motion, steps, views, digest):
        if identifier in self.ids:
            raise ValueError("duplicate episode ID")
        self.ids.append(identifier)
        self.digests.append(digest)
        self._rows.setdefault(key, []).append((identifier, motion, steps, views))

    @classmethod
    def resume(cls, directory):
        """Only use for this stream. Check ids and digests against own log."""
        mem = cls()
        mem.directory = Path(directory)
        for i, path in enumerate(sorted(mem.directory.iterdir())):
            if path.name != f"{i:08d}.npz" or path.is_symlink() or not path.is_file():
                raise ValueError(f"unexpected or missing stream entry: {path}")
            raw = path.read_bytes()
            mem._insert(*_decode(raw), sha256(raw).hexdigest())
        return mem

    def add(self, instruction, identifier, events, actions, initial):
        """Call once per verified success. Return False if not replayable."""
        if type(identifier) not in (int, str) or identifier in self.ids:
            raise ValueError("invalid or repeated episode ID")
        key, steps = _key(instruction), int(actions)
        motion, views, reason = _compile(events, steps, initial)
        self.last_add = {
            "id": identifier,
            "reason": reason,
            "path": None,
            "digest": None,
            "position": None,
            "views": list(views),
        }
        if not views:
            return False
        raw = _encode(identifier, key, motion, steps, views)
        digest = sha256(raw).hexdigest()
        pos = len(self)
        if self.directory is not None:
            path = self.directory / f"{pos:08d}.npz"
            with path.open("xb") as f:
                f.write(raw)
                f.flush()
                os.fsync(f.fileno())
            self.last_add["path"] = path.name
        self.last_add.update(digest=digest, position=pos)
        self._insert(identifier, key, motion, steps, views, digest)
        return True

    def choose(self, instruction, initial):
        """Prefer top visual rank, then RGB, then earlier successful episode."""
        pool = self._rows.get(_key(instruction), ())
        meta = {
            "parent": None,
            "route": "miss" if pool else "cold",
            "size": len(self),
            "eligible": len(pool),
            "matches": 0,
        }
        candidates = []
        for kind in ("R", "F"):
            for identifier, motion, steps, views in pool:
                if kind not in views:
                    continue
                fit = transfer.fit if kind == "R" else field.fit
                plan = fit(initial[kind], initial[kind + "0"], *views[kind], steps)
                if plan is not None:
                    candidates.append((kind, identifier, motion, plan))
        meta["matches"] = len(candidates)
        for kind, identifier, motion, plan in sorted(candidates, key=lambda x: -x[3]["rank"]):
            plan["motion"] = deepcopy(motion)
            points = transfer.register(initial["robot"], plan) if kind == "R" else field.warp(plan)
            if points is None:
                continue
            points = {i: tuple(map(float, xyz)) for i, xyz in points.items()}
            meta.update(
                route=kind,
                parent=identifier,
                rank=plan["rank"],
                sim=plan["sim"],
                anchors=plan["anchors"],
                points=points,
            )
            return (plan, points), meta
        return None, meta
