"""Align visible mug lips and plate edges independently, including partial plates."""

import re

import numpy as np

from .rim import _circle, _components


def parse(text):
    parts = text.casefold().strip(" .").split(" and put ")
    items = []
    for part in parts:
        match = re.fullmatch(
            r"(?:put |place )?(?:the )?(white|red|yellow and white) mug on (?:the )?(?:(left|right) )?plate",
            part,
        )
        if not match:
            return ()
        items.append(match.groups())
    return tuple(items)


def detect(v):
    y, x = np.nonzero(v.valid() & ~v.robot)
    p = v.back_project(x, y, v.depth[y, x])
    r, g, b = v.image[y, x].astype(float).T
    z = p[:, 2]
    mask = np.zeros_like(v.depth, np.uint8)
    mugs = {}
    plates = []

    def objects(keep):
        mask.fill(0)
        mask[y, x] = keep
        for region in _components(mask, 110):
            ids = region[y, x] & keep
            if np.count_nonzero(ids) > 50:
                yield ids

    for sl in objects((r - b > 35) & (r > 100) & (b > 20) & (z > -0.002) & (z < 0.045)):
        q = p[sl]
        h = np.quantile(q[:, 2], 0.995)
        top = q[q[:, 2] > h - 0.0025]
        if len(top) < 25:
            continue
        c, (lo, rad, hi), n = _circle(top)
        if 0.047 < rad < 0.090 and hi - lo < 0.008 and n >= 5:
            plates.append((c, rad, h))
    # At the top, adjacent silhouettes can touch. Peel each rim from the cloud.
    src = (z > 0.062) & (z < 0.195) & (p[:, 0] > 0.16) & (p[:, 0] < 0.85) & (abs(p[:, 1]) < 0.42)
    for sl in objects(src):
        for _ in range(13):
            q = p[sl]
            if len(q) < 300:
                break
            h = np.quantile(q[:, 2], 0.995)
            band = (z > h - 0.0022) & (z < h + 0.0022) & sl
            rings = []
            for a in objects(band):
                c, (lo, rad, hi), n = _circle(p[a])
                if 0.030 < rad < 0.062 and hi - lo < 0.009 and n >= 9:
                    rings.append((c, rad))
            if not rings:
                # A handle may protrude above the adjacent lip.
                sl[z > h - 0.0022] = False
                continue
            for c, rad in rings:
                local = sl & (np.linalg.norm(p[:, :2] - c, axis=1) < rad + 0.005)
                if local.sum() < 220:
                    continue
                name = (
                    "yellow and white"
                    if np.mean((g - b)[local] > 24) > 0.047
                    else "red"
                    if np.mean((r - g)[local] > 24) > 0.047
                    else "white"
                )
                mugs[name] = None if name in mugs else (c, rad, h)
                sl[local] = False
            sl[band] = False
    return mugs, sorted(plates, key=lambda a: a[0][1])


def act(robot, host, note, instruction):
    jobs = parse(instruction)
    if not jobs:
        return "unknown command"
    mugs, plates = detect(host.views()["agentview"])
    note("vessels", mugs, plates)
    plan = []
    for label, side in jobs:
        if not mugs.get(label) or len(plates) != (2 if side else 1):
            return "ambiguous rims"
        (x, y), radius, top = mugs[label]
        (dx, dy), _, _ = plates[-1 if side == "right" else 0]
        # Grasp the side away from the handle. Pick the pad axis by free
        # space in the annulus around each lip, accounting for arm reach.
        view = host.views()["agentview"]
        yy, xx = np.nonzero(view.valid() & ~view.robot)
        p = view.back_project(xx, yy, view.depth[yy, xx])
        rel = p[:, :2] - (x, y)
        costs = []
        for direction in (-1, 1):
            hit = (
                (abs(rel[:, 0]) < 0.04)
                & (rel[:, 1] * direction > radius + 0.01)
                & (rel[:, 1] * direction < radius + 0.068)
                & (p[:, 2] > 0.035)
                & (p[:, 2] < top + 0.05)
            )
            costs.append((int(hit.sum()) + 3 * int(direction * dy < 0), direction))
        offset = min(costs)[1] * (radius - 0.004)
        z = top - 0.022
        clearance = top + 0.096
        steps = [
            (x, y + offset, top + 0.077),
            (x, y + offset, z),
            (x, y + offset, clearance),
            (dx, dy + offset, clearance),
            (dx, dy + offset, z + 0.016),
        ]
        if not all(robot.goto(pt, pitch=90, yaw=0, dry_run=True).ok for pt in steps):
            return "unreachable"
        plan.append(steps)
    for a, b, c, d, e in plan:
        if not robot.goto(a, pitch=90, yaw=0, grip=1.0).ok:
            return "approach failed"
        if not robot.goto(b).ok:
            return "descent failed"
        gr = robot.gripper(0.0)
        note("grasp", gr)
        if not gr.holding:
            return "empty"
        for pt in [c, d, e]:
            m = robot.goto(pt)
            if not m.ok and m.err_mm > 12:
                note(m)
                return "carry failed"
        note("opened", robot.gripper(1.0))
        if not robot.goto(by=(0.0, 0.0, 0.092)).ok:
            return "retreat blocked"
    return "placed"
