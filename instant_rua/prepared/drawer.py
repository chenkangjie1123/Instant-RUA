"""Drawer handling with calibrated RGB-D and the public Fast-RUA robot proxy."""

import re

import cv2
import numpy as np


def parse(instruction):
    s = " ".join(instruction.strip(" .").casefold().split())
    s = re.sub(r"\b(?:the|wooden|akita|black) ", "", s)
    if re.fullmatch(r"(?:place|put) bowl on top of (?:drawer|cabinet)", s):
        return "top", "on"
    m = re.fullmatch(
        r"(?:slide open|open|pull out) (top|upper|middle|center|bottom|lower)"
        r"(?: layer of)? (?:drawer|cabinet)(?: of cabinet)?"
        r"(?: and (?:put|place) (bowl|cream cheese(?: box)?) "
        r"(?:inside|in it|inside it|in drawer))?",
        s,
    )
    if not m:
        return ()
    layer = {"upper": "top", "center": "middle", "lower": "bottom"}.get(m[1], m[1])
    if not m[2]:
        return layer, "open"
    if layer != "top":
        return ()
    return layer, ("inside" if m[2] == "bowl" else "cheese")


def _points(view):
    y, x = np.nonzero(view.valid())
    return view.back_project(x, y, view.depth[y, x]), (y, x)


def _cabinet(p, layer="top"):
    # The largest shelf plane above the kitchenware. Check that one edge
    # has a horizontal pull bar and enough clearance above it.
    x, y, z = p.T
    region = (x > 0.1) & (x < 0.87) & (abs(y) < 0.48)
    area = region & (z > 0.16) & (z < 0.28)
    if area.sum() < 1500:
        return
    top = np.bincount(np.rint(z[area] * 1000).astype(int)).argmax() / 1000.0
    lid = p[area & (abs(z - top) < 0.002)]
    if len(lid) < 1500:
        return
    lo, hi = np.quantile(lid, [0.002, 0.998], axis=0)
    if not (0.195 < hi[0] - lo[0] < 0.315 and 0.08 < hi[1] - lo[1] < 0.26):
        return
    center = (hi + lo) / 2
    choices = []
    for side in (1, -1):
        edge = hi[1] if side == 1 else lo[1]
        depth = (y - edge) * side
        q = p[
            (abs(x - center[0]) < 0.07)
            & (depth > 0.014)
            & (depth < 0.05)
            & (z > top - 0.20)
            & (z < top - 0.02)
        ]
        if len(q) < 195:
            continue
        q = q[np.argsort(q[:, 2])]
        bars = []
        for group in np.split(q, np.flatnonzero(np.diff(q[:, 2]) > 0.012) + 1):
            low, high = group.min(0), group.max(0)
            if (
                len(group) >= 65
                and 0.066 < high[0] - low[0] < 0.111
                and 0.008 < high[2] - low[2] < 0.023
            ):
                bars.append((low + high) / 2)
        # Require all three distinct, vertically aligned pulls before choosing
        # by height. A partially observed stack does not establish rank.
        if len(bars) != 3 or np.ptp(np.array(bars)[:, :2], axis=0).max() > 0.01:
            continue
        gap = np.diff(np.array(bars)[:, 2])
        if gap.min() > 0.045 and gap.max() < 0.09 and np.ptp(gap) < 0.013:
            choices.append((bars[("bottom", "middle", "top").index(layer)], edge, side, top))
    if len(choices) == 1:
        return choices[0]


def _loose(view, cheese):
    p, pixels = _points(view)
    x, y, z = p.T
    floor = (x > 0.16) & (x < 0.83) & (abs(y) < 0.4) & (abs(z) < 0.05)
    if floor.sum() < 1000:
        return
    table = np.bincount(np.rint((z[floor] + 0.05) * 1000).astype(int)).argmax() / 1000 - 0.05
    # Look for the upper lip or the flat cardboard lid above the table.
    candidates = []
    for height in (0.018,) if cheese else (0.049, 0.075):
        points = (abs(z - table - height) < 0.0024) & (x > 0.16) & (x < 0.83) & (abs(y) < 0.4)
        candidates.extend(_components(view, p, pixels, points, cheese, height))
    if len(candidates) == 1:
        return candidates[0]


def _components(view, p, pixels, points, cheese, height):
    mask = np.zeros(view.depth.shape, np.uint8)
    mask[pixels] = points
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    _, labels = cv2.connectedComponents(mask)
    ids = labels[pixels]
    found = []
    for i in np.flatnonzero(np.bincount(ids[points]) > 95):
        q = p[points & (ids == i)]
        dx, dy, _ = np.ptp(q, axis=0)
        if cheese:
            if 0.067 < dx < 0.09 and 0.031 < dy < 0.05:
                found.append((q.min(0) + q.max(0)) / 2)
        elif 0.084 < dx < 0.19 and 0.084 < dy < 0.19:
            xy = q[:, :2]
            u, v = np.linalg.lstsq(np.c_[2 * xy, np.ones(len(xy))], (xy * xy).sum(1), rcond=None)[
                0
            ][:2]
            r = np.linalg.norm(xy - (u, v), axis=1)
            if (
                0.048 < np.median(r) < 0.091
                and np.std(r) < 0.006
                and abs(np.median(r) - height) < 0.012
            ):
                found.append(np.array([u, v, np.median(q[:, 2])]))
    return found


def _front(robot, host, note, cabinet, layer):
    """Reach between adjacent handles with the fingers stacked vertically."""
    (x, y, z), _, side, top = cabinet
    middle = layer == "middle"
    x -= 0.021 if middle else 0.014
    grip = 0.68 if middle else 0.53
    pitch = 10 if middle else 40

    def at(dist, h):
        return (x, y + side * dist, h)

    poses = [
        at(0.20, top - 0.017),
        at(0.175, z + 0.008) if middle else at(0.12, z + 0.038),
        at(0.005 if middle else -0.004, z + 0.003),
    ]
    angles = {"pitch": pitch, "yaw": -80 * side, "roll": -90 * side}
    if any(not robot.goto(p, dry_run=True, **angles).ok for p in poses):
        return "front grasp unreachable"
    for p in poses:
        result = robot.goto(p, grip=grip, **angles)
        if not result.ok and result.err_mm > 12:
            note("front approach", result)
            return "front approach blocked"
    closed = robot.gripper("close")
    note("handle pinch", closed)
    if not closed.holding:
        return "missed handle"
    note("draw", robot.goto(at(0.169, z + 0.001)))
    robot.gripper(grip)
    robot.goto(at(0.245, z + 0.028))
    return "drawer extended" if _extension(host, note, cabinet) else "pull unconfirmed"


def _pull(robot, host, note, cabinet):
    (x, y, z), _edge, side, top = cabinet
    # Let one open finger ride on the pull bar and draw it out under load.
    # Vertical tracking error is expected during this frictional contact.
    x -= 0.012
    y += side * 0.033
    if not robot.goto((x, y, top + 0.024), pitch=82, yaw=0, roll=0, grip=1.0).ok:
        return
    engage = robot.goto((x, y, z))
    note("engage", engage)
    if not z + 0.008 < engage.at[2] < z + 0.027:
        return
    sweep = robot.goto((x, y + side * 0.16, z))
    note("sweep", sweep)
    if not robot.goto(by=(0, 0, 0.065)).ok:
        return
    return _extension(host, note, cabinet)


def _extension(host, note, cabinet):
    # Measure extension in a fresh view, independently of end-effector travel.
    (x, y, z), _, side, _top = cabinet
    p, _ = _points(host.views()["agentview"])
    u, v, w = p.T
    travel = (v - y) * side
    visible = (abs(u - x) < 0.045) & (abs(w - z) < 0.008) & (travel > 0.09) & (travel < 0.20)
    if visible.sum() < 50:
        return
    length = np.quantile(travel[visible], 0.95) - 0.008
    note("extension", round(length, 4))
    return length if length > 0.115 else None


def act(robot, host, note, instruction):
    task = parse(instruction)
    if not task:
        return "unsupported drawer instruction"
    layer, goal = task
    view = host.views()["agentview"]
    cabinet = _cabinet(_points(view)[0], layer)
    note("cabinet", cabinet)
    if cabinet is None:
        return "unresolved drawer"
    if layer != "top":
        return _front(robot, host, note, cabinet, layer)
    (cx, _cy, _cz), edge, side, top = cabinet
    cheese = goal == "cheese"
    if goal != "open":
        item = _loose(view, cheese)
        note("source", item)
        if item is None:
            return "unresolved source"
        x, y, z = item
        if goal == "inside" and (y - edge) * side < 0.26:
            # Clear the moving drawer's footprint with one finger inside the
            # bowl. Keep it on the work surface and reacquire after sliding.
            start = (x, y + (0.058 if z > 0.05 else 0.036) * side, z - 0.016)
            if not robot.goto((x, start[1], z + 0.043), pitch=90, yaw=0, roll=0, grip=1.0).ok:
                return "slide approach"
            if not robot.goto(start).ok:
                return "slide contact"
            if not robot.goto((x, edge + (0.397 if z > 0.05 else 0.357) * side, start[2])).ok:
                return "slide"
            if not robot.goto(by=(0, 0, 0.047)).ok:
                return "slide retreat"
    if goal != "on":
        extension = _pull(robot, host, note, cabinet)
        if not extension:
            return "pull unconfirmed"
        if goal == "open":
            return "drawer extended"
        # Target the middle of the newly exposed aperture.
        dest = edge + side * (0.50 * extension)
        item = _loose(host.views()["agentview"], cheese)
        note("updated source", item)
        if item is None:
            return "source occluded"
    else:
        dest = edge - side * 0.068
    x, y, z = item
    bias = 0 if cheese else (0.067 if z > 0.05 else 0.04) * side
    h = z - (0.013 if cheese else 0.016)
    if cheese and not robot.goto((x, y + 0.026 * side, top + 0.029), pitch=90).ok:
        return "clear handle"
    if not robot.goto((x, y + bias, z + 0.052), pitch=90, yaw=0, roll=0, grip=1.0).ok:
        return "approach"
    if not robot.goto((x, y + bias, h)).ok:
        return "contact"
    g = robot.gripper("close")
    note("grip", g)
    if not g.holding:
        return "miss"
    if not robot.goto((x, y + bias, top + 0.057)).ok:
        return "lift"
    if not robot.goto((cx - 0.018, dest + bias, top + 0.057), pitch=80).ok:
        return "transit"
    drop = top + (0.055 if goal == "on" else 0.009)
    if not robot.goto((cx - 0.018, dest + bias, drop)).ok:
        return "lower"
    note("release", robot.gripper("open"))
    robot.goto(by=(0, 0, 0.065))
    return "placement attempted"
