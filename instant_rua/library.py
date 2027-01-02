"""Compile robot commands and align their contacts in the robot frame."""

import json
from functools import lru_cache

import cv2
import numpy as np

CAM = "agentview"
FOCAL = 256 / np.tan(np.pi / 8)  # native 512 camera, checked against the live proxy


def _features(rgb):
    # Keep luminance and opponent colors at half resolution. Match within a
    # local window, not at a predetermined target pixel.
    half = cv2.resize(rgb, (256, 256), interpolation=cv2.INTER_AREA)
    ycc = cv2.cvtColor(cv2.GaussianBlur(half, (5, 5), 0.85), cv2.COLOR_RGB2YCrCb)
    coarse = cv2.resize(ycc, (24, 24), interpolation=cv2.INTER_AREA)
    return ycc, coarse.astype(np.int16)


def _project(pose, point, margin):
    p = (np.asarray(point) - pose[:3, 3]) @ pose[:3, :3]
    if p[2] <= 0:
        return None
    uv = 255.5 + FOCAL * p[:2] / p[2]
    if min(uv) < margin or max(uv) >= 512 - margin:
        return None
    return np.rint((uv - 0.5) / 2).astype(int).tolist()


def _program(events, total):
    motion = []
    count = 0
    for e in events:
        k = e["kind"]
        if e.get("dry_run"):
            continue
        if k == "prefix_wait" or (k == "robot_call_timing" and e["name"] == "wait"):
            # Only language-agent calls pass through the kernel's timing log.
            n = str(e["steps"]) if k == "prefix_wait" else e["args"]
            if not n.isdigit() or not 1 <= int(n) <= 400:
                return None
            count += int(n)
            motion.append(["wait", int(n)])
            continue
        if k not in ("goto", "gripper", "home", "arc", "push_arc"):
            continue
        r = e["result"]
        steps = int(r.get("steps", 0))
        if not steps:
            continue
        count += steps
        if k == "goto" and not r.get("blocked") and not r.get("jammed"):
            if e["grip"] is not None and e["grip"] < 0.95:
                return None
            motion.append(["goto", e["target"], e["angles"], e["grip"], e["speed"]])
        elif k == "gripper":
            if e.get("light") or 0.05 < e["opening"] < 0.95:
                return None
            motion.append(["gripper", e["opening"]])
        else:
            return None
    # Reject incomplete traces, including unsupported implicit motions.
    if count != total or not 2 <= len(motion) <= 40:
        return None
    return motion


def _anchors(motion):
    """Find the waypoint before each close/release, including interrupted drops."""
    anchors, last, holding = [], None, False
    for i, op in enumerate(motion):
        if op[0] == "goto":
            if holding and op[3] is not None:
                anchors.append((last, False))
                holding = False
            last = i
        elif op[0] == "gripper":
            closing = op[1] <= 0.05
            if last is None or (closing and holding):
                return []
            if closing or holding:
                anchors.append((last, closing))
            holding = closing
    if last is None:
        return []
    if holding:
        anchors.append((last, False))
    if not anchors:
        # Nonprehensile moves: register the first low approach and final point.
        low = min(
            i
            for i, m in enumerate(motion)
            if m[0] == "goto" and m[1][2] <= min(x[1][2] for x in motion if x[0] == "goto") + 0.01
        )
        anchors = [(low, True), (last, False)]
    distinct = []
    for i, close in anchors:
        if (
            distinct
            and np.linalg.norm(np.subtract(motion[i][1][:2], motion[distinct[-1][0]][1][:2]))
            < 0.022
        ):
            continue
        distinct.append((i, close))
    return distinct


def _register(robot, plan):
    motion = plan["motion"]
    offsets = {}
    # Use the actual camera to lift each relative displacement onto the
    # corresponding contact plane. Compute all corrections before moving.
    for i, uv, delta in plan["anchors"]:
        p = motion[i][1]
        pixel = robot.to_pixel(tuple(p), CAM)
        if pixel is None or np.linalg.norm(np.asarray(pixel) - (2 * np.asarray(uv) + 0.5)) > 5:
            return None
        gap = np.zeros(2)
        if any(delta):
            base = robot.to_world(CAM, tuple(pixel), z=p[2]).xyz
            q = tuple(float(a + b) for a, b in zip(pixel, delta))
            shifted = robot.to_world(CAM, q, z=p[2]).xyz
            if base is None or shifted is None:
                return None
            gap = np.subtract(shifted[:2], base[:2])
            if not np.isfinite(gap).all() or np.linalg.norm(gap) > 0.065:
                return None
        offsets[i] = gap
    return align(motion, list(offsets.items()), radius=0.09)


def align(motion, offsets, radius):
    """Bind a waypoint by distance in the table plane plus 2 mm per command."""
    corrected = {}
    for j, op in enumerate(motion):
        if op[0] != "goto":
            continue
        p = np.array(op[1], dtype=float)
        distances = [(np.linalg.norm(p[:2] - motion[i][1][:2]), i, delta) for i, delta in offsets]
        distance, _, shift = min(distances, key=lambda item: item[0] + 0.002 * abs(j - item[1]))
        if distance < radius:
            p[:2] += shift
        corrected[j] = tuple(p.tolist())
    return corrected


@lru_cache(maxsize=4)
def load(path):
    """Open a frozen bank of commands, scene descriptors and contact patches."""
    with np.load(path, allow_pickle=False) as archive:
        index = json.loads(archive["index"].tobytes())
        return {
            text: [
                (
                    motion,
                    archive[base],
                    [(i, p, close, archive[k]) for i, p, close, k in refs],
                    steps,
                )
                for motion, base, refs, steps in rows
            ]
            for text, rows in index.items()
        }
