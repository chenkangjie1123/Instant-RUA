"""Carry a visible bowl by its rim. Only the external RGB-D image and public tools are used."""

import re
from typing import NamedTuple

import cv2
import numpy as np


def parse(instruction):
    """A single bowl-to-plate relation, or None if another controller should handle it."""
    s = " ".join(instruction.lower().strip(" .").split())
    s = re.sub(r"\b(?:the|akita|black)\s+", "", s)
    task = re.fullmatch(
        r"(?:pick(?: up)?|put|place) bowl(.*?)(?: and (?:put|place) it)? on plate", s
    )
    if task:
        relation = task[1].strip()
        if not relation:
            return "single"
        if re.fullmatch(
            r"(?:from|at|in|on) (?:table (?:center|centre|middle)|(?:center|centre|middle) of table)",
            relation,
        ):
            return "table center"
        if relation in ("on stove", "on top of stove", "from stove"):
            return "on stove"
        if relation in ("between plate and ramekin", "between ramekin and plate"):
            return "between"
        if relation in (
            "next to ramekin",
            "next to plate",
            "next to cookies box",
            "on ramekin",
            "on cookies box",
            "on wooden cabinet",
            "in top layer of wooden cabinet",
        ):
            return relation
    return None


class Ring(NamedTuple):
    xy: np.ndarray
    radius: float
    top: float


def _circle(q):
    """Least squares circle in the horizontal plane, with an angular coverage test."""
    xy = q[:, :2]
    center = np.linalg.lstsq(np.c_[2 * xy, np.ones(len(q))], (xy**2).sum(1), rcond=None)[0][:2]
    delta = xy - center
    radius = np.linalg.norm(delta, axis=1)
    phi = np.arctan2(delta[:, 1], delta[:, 0])
    bins = np.unique(np.floor((phi + np.pi) * 8 / np.pi))
    return center, np.quantile(radius, [0.1, 0.5, 0.9]), len(bins)


def _components(mask, size, opening=False):
    kernel = np.ones((5, 5), "uint8")
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
    if opening:
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
    n, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
    for i in range(1, n):
        if stats[i, 4] >= size:
            yield labels == i


def _burner(ring, base, points, colors):
    # Evidence for a burner under this bowl: a raised, dark circular band
    # and a slightly lower bright metal panel, both local to the measured rim.
    support = ring.top - 0.95 * ring.radius
    if support < base + 0.015:
        return False
    delta = points[:, :2] - ring.xy
    d = np.linalg.norm(delta, axis=1)
    neutral = np.ptp(colors, axis=1) < 25
    shade = colors.mean(axis=1)
    dz = support - points[:, 2]
    metal = neutral & (shade > 135) & (d < 2.6 * ring.radius) & (dz > 0.001) & (dz < 0.016)
    band = (
        neutral
        & (shade < 100)
        & (d < 1.6 * ring.radius)
        & (d > 0.9 * ring.radius)
        & (np.abs(dz) < 0.005)
    )
    if metal.sum() < 160 or band.sum() < 100:
        return False
    arc = np.arctan2(delta[band, 1], delta[band, 0])
    return len(np.unique(np.floor(arc * 4 / np.pi))) >= 3 and np.std(dz[metal]) < 0.005


def _scene(view, relation=None):
    # RGB/depth rasterization can leave a one-pixel halo at the robot mask.
    robot = cv2.dilate(view.robot.astype(np.uint8), np.ones((5, 5), np.uint8))
    ys, xs = np.nonzero(view.valid() & (robot == 0))
    points = view.back_project(xs, ys, view.depth[ys, xs])
    z = points[:, 2]
    heights = z[np.abs(z) < 0.25]
    if len(heights) < 500:
        return
    base = np.bincount(np.rint((heights + 0.25) * 1000).astype(int)).argmax() / 1000 - 0.25
    im = view.image.astype(np.float32)
    red, _, blue = im.transpose(2, 0, 1)
    # A thin, warm-coloured band around a flat neutral plate; the band may be
    # red or yellow. The small rectangular printed carton is a separate anchor.
    warm = (red - blue > 35) & (red > 100) & (blue > 20)
    painted = warm[ys, xs] & (z > base + 0.002) & (z < base + 0.050)
    mask = np.zeros_like(view.depth, np.uint8)
    mask[ys, xs] = painted
    plates, boxes = [], []
    for region in _components(mask, 90):
        q = points[region[ys, xs] & painted]
        if len(q) < 40:
            continue
        center, (low, r, high), coverage = _circle(q)
        if 0.044 < r < 0.09 and high - low < 0.031 and coverage >= 10:
            plates.append(Ring(center, r, np.quantile(q[:, 2], 0.99)))
        elif high < 0.042:
            boxes.append(q)
    if len(plates) != 1:
        return
    # Bowl interiors have strong neutral texture. Only the measured top few
    # millimetres are used to fit the lip, excluding the visible inner wall.
    lum = im.mean(axis=2)
    var = cv2.blur(lum * lum, (5, 5)) - cv2.blur(lum, (5, 5)) ** 2
    texture = (var > 100) & (np.abs(red - blue) < 21) & (lum > 18) & (lum < 224)
    mask.fill(0)
    # A tall fixture may merge in image space with a bowl on a low burner.
    # Restrict the burner search to raised, compact tabletop components.
    stove = relation == "on stove"
    lo, hi = (0.034, 0.155) if stove else (0.002, 0.40)
    mask[ys, xs] = texture[ys, xs] & (z > base + lo) & (z < base + hi)
    bowls, ramekins = [], []
    for region in _components(mask, 430, True):
        q = points[region[ys, xs]]
        # A single texture component can include rims that touch in image
        # space. Peel the measured disk in 3-D before seeking a second lip.
        for _ in range(2):
            if len(q) < 240:
                break
            top = np.quantile(q[:, 2], 0.99)
            lip = q[q[:, 2] > top - 0.0028]
            if stove:
                lip = lip[lip[:, 2] < top + 0.0008]
            if top < base + 0.032 or len(lip) < 35:
                break
            center, (low, r, high), coverage = _circle(lip)
            if coverage < 6:
                # A supported bowl can lean. Expand the top slice until the
                # arc is long enough for a well-conditioned circle fit.
                lip = q[q[:, 2] > top - 0.011]
                center, (low, r, high), coverage = _circle(lip)
            if np.linalg.norm(center - plates[0].xy) < plates[0].radius:
                break
            if not (0.034 < r < 0.097 and high - low < 0.009 and coverage >= 6):
                break
            (bowls if r > 0.048 else ramekins).append(Ring(center, r, top))
            q = q[np.linalg.norm(q[:, :2] - center, axis=1) > r + 0.004]
    if stove:
        colors = im[ys, xs]
        bowls = [b for b in bowls if _burner(b, base, points, colors)]
    carton = np.median(np.vstack(boxes)[:, :2], axis=0) if boxes else None
    return base, plates[0], bowls, ramekins, carton, points


def _source(relation, base, plate, bowls, ramekins, carton, points):
    if not bowls:
        return
    if relation in ("single", "on stove"):
        return bowls[0] if len(bowls) == 1 else None
    if relation == "table center":
        # Infer the exposed work surface in metric coordinates. A bowl on a
        # box, shelf, burner or ramekin does not count as resting on the table.
        table = points[np.abs(points[:, 2] - base) < 0.0018, :2]
        if len(table) < 1000:
            return
        lo, hi = np.quantile(table, [0.01, 0.99], axis=0)
        span = hi - lo
        if np.min(span) < 0.35:
            return
        center = (hi + lo) / 2
        candidates = [
            b
            for b in bowls
            if abs(b.top - 0.95 * b.radius - base) < 0.012
            and np.linalg.norm((b.xy - center) / span) < 0.25
        ]
        return candidates[0] if len(candidates) == 1 else None
    if relation == "between" or relation == "next to ramekin":
        if len(ramekins) != 1:
            return
        ref = ramekins[0].xy
        if relation == "between":
            anchor = (ref + plate.xy) / 2
        else:
            anchor = ref
    elif relation == "next to plate":
        anchor = plate.xy
    elif relation == "next to cookies box" and carton is not None:
        anchor = carton
    else:
        # Use support height, not the absolute position of any fixture. The
        # shallow carton, deeper ramekin and elevated drawer are distinguishable.
        def support(b):
            return b.top - 0.95 * b.radius - base

        levels = {
            "on cookies box": (0.010, 0.032),
            "on ramekin": (0.032, 0.068),
            "on wooden cabinet": (0.20, 0.35),
            "in top layer of wooden cabinet": (0.10, 0.20),
        }
        if relation not in levels:
            return
        lo, hi = levels[relation]
        matches = [b for b in bowls if lo < support(b) < hi]
        return matches[0] if len(matches) == 1 else None
    order = sorted((np.linalg.norm(b.xy - anchor), i) for i, b in enumerate(bowls))
    if len(order) == 1 and order[0][0] > 0.22:
        return
    if len(order) == 1 or order[0][0] + 0.012 < order[1][0]:
        return bowls[order[0][1]]


def _plan(robot, bowl, plate, points):
    # Rank radial pinch directions. Keep the outer finger clear of nearby
    # fixtures and prefer grasps which keep both endpoints inside arm reach.
    src, dst, r = bowl.xy, plate.xy, bowl.radius
    d = points[:, :2] - src
    dist = np.linalg.norm(d, axis=1)
    line = dst - src
    length2 = line @ line
    if length2 < 0.06**2:
        return
    local = d[(dist > r + 0.003) & (dist < r + 0.078) & (points[:, 2] > bowl.top - 0.034)]
    progress = np.clip(d @ line / length2, 0.0, 1.0)
    cross = np.linalg.norm(d - progress[:, None] * line, axis=1)
    obstacle = points[(dist > r + 0.007) & (cross < r + 0.012), 2]
    # Reject isolated depth discontinuities around silhouettes.
    clear = np.quantile(obstacle, 0.998) if len(obstacle) else plate.top
    depth = min(0.019, 0.26 * r)
    pick_z = bowl.top - depth
    place_z = plate.top + 0.95 * r - depth + 0.015
    pre_z = bowl.top + 0.057
    carry_z = max(pre_z, place_z + 0.045, clear + 0.95 * r - depth + 0.023)
    if carry_z > 0.39:
        return
    options = []
    # The bowl is approximated by its swept disk. A straight descent is
    # sufficient when its bottom clears every measured surface below it.
    # Otherwise hold height until the obstruction has passed.
    sweep = (cross < r + 0.010) & (dist > r + 0.005)
    end = progress[sweep] + np.sqrt((r + 0.010) ** 2 - cross[sweep] ** 2) / np.sqrt(length2)
    bottom = place_z - (0.95 * r - depth)
    obstructions = end[points[sweep, 2] > bottom - 0.010]
    pivot = min(1.0, np.max(obstructions, initial=0.0))
    if bowl.top - 0.95 * r > bottom - 0.010:
        pivot = max(pivot, min(1.0, (2 * r + 0.008) / np.sqrt(length2)))
    # 3-D clearance of the wrist over the path and at both endpoints.
    high = (
        ((points[:, 2] > carry_z + 0.052) & (cross < 0.17))
        | ((points[:, 2] > place_z + 0.052) & (np.linalg.norm(d - line, axis=1) < 0.16))
        | ((points[:, 2] > pick_z + 0.052) & (dist < 0.16))
    ) & (dist > r + 0.010)
    corridor = (d - progress[:, None] * line)[high][::5]
    for yaw in (0, 30, -30, 60, -60, 86, -86):
        a = np.deg2rad(yaw)
        for side in (-1, 1):
            direction = np.array([-np.sin(a), np.cos(a)]) * side
            offset = 0.81 * r * direction
            f = local - offset
            fingers = np.abs(f @ direction)
            along = np.abs(f[:, 0] * direction[1] - f[:, 1] * direction[0])
            reach = max(np.linalg.norm(src + offset), np.linalg.norm(dst + offset))
            extension = max(0.0, np.linalg.norm(src + offset) - 0.67) * max(0.0, pick_z - 0.11)
            wrist = np.linalg.norm(corridor - offset, axis=1)
            avoid = np.clip(0.095 - wrist, 0, 0.04).sum()
            for opening in (1.0, 0.70):
                hit = np.maximum(along - 0.017, fingers - (0.016 + opening * 0.040))
                risk = np.clip(0.005 - hit, 0, 0.010).sum() / 0.010
                if risk > 10:
                    continue
                cost = (
                    risk
                    + 360 * extension
                    + max(0, reach - 0.70) * 100
                    + abs(yaw) * 0.027
                    + 20 * (1 - opening)
                    + avoid
                )
                options.append((cost, yaw, offset, opening))
    for _, yaw, offset, opening in sorted(options, key=lambda op: op[0]):
        poses = [(*(src + offset), h) for h in (pre_z, pick_z, carry_z)]
        if pivot > 0:
            poses.append((*(src + offset + pivot * line), carry_z))
        poses.append((*(dst + offset), place_z))
        if all(robot.goto(pose, yaw=yaw, pitch=90, dry_run=True).ok for pose in poses):
            return yaw, poses, opening


def act(robot, host, note, instruction):
    relation = parse(instruction)
    if not relation:
        return "outside bowl-to-plate grammar"
    scene = _scene(host.views()["agentview"], relation)
    if scene is None:
        return "plate unresolved"
    base, plate, bowls, ramekins, carton, points = scene
    bowl = _source(relation, base, plate, bowls, ramekins, carton, points)
    note("rim", relation, "choices", len(bowls), "source", bowl, "plate", plate)
    if bowl is None:
        return "ambiguous bowl"
    plan = _plan(robot, bowl, plate, points)
    if plan is None:
        return "no safe reachable rim"
    yaw, (pre, pick, lift, *delivery), opening = plan
    note("pinch", yaw, "open", opening, "path", np.round(plan[1], 4))
    if not robot.goto(pre, yaw=yaw, pitch=90, grip=opening).ok:
        return "approach"
    if not robot.goto(pick).ok:
        return "contact"
    grip = robot.gripper("close")
    note("grip", grip)
    if not grip.holding:
        return "missed"
    lifted = robot.goto(lift)
    if not lifted.ok:
        return "lift"
    # A grip warning makes a simultaneous horizontal move and descent less
    # predictable. Stop above the destination and settle vertically instead.
    if lifted.notes and len(delivery) == 1:
        above = (*delivery[0][:2], lift[2])
        if robot.goto(above, dry_run=True).ok:
            note("lift warning, vertical release", lifted.notes)
            delivery.insert(0, above)
    for pose in delivery:
        if not robot.goto(pose).ok:
            return "delivery"
    robot.gripper("open")
    robot.goto(by=(0, 0, 0.075))
    return "released"
