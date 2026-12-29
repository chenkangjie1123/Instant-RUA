"""Propose contact programs from two complementary observation frames.
All candidates operate through the same Cartesian arm proxy. No task IDs.
"""

from copy import deepcopy

import numpy as np

from .. import field, transfer


def retime(motion, points, words):
    """Collapse an interrupted carry to a single lift, overhead traverse and descent.
    Overlap release and retreat only when the payload approaches support.
    """
    motion = deepcopy(motion)
    points = dict(points)
    closes = [j for j, c in enumerate(motion) if c[0] == "gripper" and c[1] < 0.05]
    if not closes:
        return motion, points
    puts = "place" in words or "put" in words or "push" in words
    if not puts:
        return motion, points
    skip = set()
    for close in closes:
        before = close - 1
        if before not in points:
            continue
        end = next(
            (
                j
                for j in range(close + 1, len(motion))
                if motion[j][0] == "gripper"
                or (motion[j][0] == "goto" and motion[j][3] is not None)
            ),
            len(motion),
        )
        path = [j for j in range(close + 1, end) if j in points]
        if len(path) < 3:
            continue
        obj = np.array(points[before])
        dst = np.array(points[path[-1]])
        if np.linalg.norm(obj[:2] - dst[:2]) < 0.068:
            continue
        if np.linalg.norm(obj[:2] - points[path[0]][:2]) > 0.039:
            continue
        if not all(motion[j][0] == "goto" for j in range(close + 1, end)):
            continue
        pre = before - 1
        if pre in points and np.linalg.norm(np.subtract(points[pre][:2], obj[:2])) < 0.045:
            x, y, z = points[pre]
            points[pre] = (x, y, max(obj[2] + 0.055, z - 0.032))
        # Preserve headroom near fixtures. A second correction usually implies an obstacle.
        z = max(points[j][2] for j in path)
        overhead = 0.046 if "basket" in words else 0.066
        clearance = max(obj[2] + overhead, dst[2] + overhead)
        if "basket" in words:
            clearance = max(clearance, obj[2] + 0.171)
        if len(path) > 3:
            z = max(z, clearance) + 0.026
        else:
            z = max(z - 0.023, clearance)
        lift, above = path[0], path[-2]
        points[lift] = (*obj[:2], z)
        points[above] = (*dst[:2], z)
        skip.update(path[1:-2])
        if end + 1 in points and motion[end][0] == "gripper" and motion[end][1] >= 0.95:
            p = points[end + 1]
            if p[2] > dst[2] + 0.04 and np.linalg.norm(np.subtract(p[:2], dst[:2])) < 0.034:
                skip.add(end)
                motion[end + 1][3] = 1.0
    keep = [i for i in range(len(motion)) if i not in skip]
    return [motion[i] for i in keep], {i: points[j] for i, j in enumerate(keep) if j in points}


# Feature order is part of the frozen selector. With a shortened carry, only
# the "fast" flag changes. Geometry still describes the parent trajectory.
_TERMS = (
    "basket",
    "bowl",
    "plate",
    "book",
    "stove",
    "moka",
    "mug",
    "drawer",
    "both",
    "on the",
    "push",
)


def features(words, plan, points, src, index, fast, n):
    motion, anchors = plan["motion"], plan["anchors"]
    shifts = np.asarray(
        [np.linalg.norm(np.subtract(points[j][:2], motion[j][1][:2])) for j, *_ in anchors]
    )
    path = list(points.values())
    length = sum(np.linalg.norm(np.subtract(a, b)) for a, b in zip(path[1:], path))
    heights = [float(motion[j][1][2]) for j in points]
    reach = max(float(np.hypot(*p[:2])) for p in path)
    closes = sum(int(c[0] == "gripper" and c[1] < 0.05) for c in motion)
    rank, sim = plan["rank"], plan["sim"]
    values = [
        src == "F",
        index,
        fast,
        min(n, 4) / 4,
        rank,
        sim,
        min(sim, 0.85),
        sim - rank,
        shifts.max() * 10,
        shifts.mean() * 10,
        len(anchors) * 0.25,
        closes * 0.5,
        len(motion) * 0.1,
        length,
        max(heights) * 3,
        min(heights) * 10,
        reach,
        reach > 0.75,
        *(term in words for term in _TERMS),
    ]
    return list(map(float, values))


def proposals(robot, host, rgb, words, data_dir):
    """Retain up to two matches per view and shorten each view's first match."""
    out = {}
    # Insertion order resolves ties. R denotes an RGB match, F a metric field,
    # and the C prefix denotes a shorter carry.
    for src in ("R", "F"):
        if src == "R":
            matches = transfer.match(rgb, words, data_dir / "bank_2.npz")
        else:
            matches = field.match(field.live(host), words, data_dir / "fields_2.npz")
        index = 0
        for plan in matches:
            points = field.warp(plan) if src == "F" else transfer.register(robot, plan)
            if points is None:
                continue
            for fast in range(2 - index):
                label = "C" + src if fast else src + str(index)
                feat = features(words, plan, points, src, index, fast, len(matches))
                motion = plan["motion"]
                cmd, goals = retime(motion, points, words) if fast else (motion, points)
                out[label] = ({**plan, "motion": cmd}, goals, feat)
            index += 1
            if index == 2:
                break
    return out
