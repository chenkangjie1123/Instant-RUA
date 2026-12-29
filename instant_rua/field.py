"""Register contacts in metric space. Scene descriptors contain public RGB-D only."""

import cv2
import numpy as np

from .library import align, load

S = 500.0
DIM = 512
ORIGIN = np.array([0.012, 0.512])


def raster(image, depth, pose, focal, robot):
    # Row increases with x. Column increases with y.
    y, x = np.nonzero((depth > 0.08) & (depth < 2.0) & ~robot)
    d = depth[y, x]
    xyz = (
        np.stack(((x - 255.5) * d / focal, (255.5 - y) * d / focal, -d), 1) @ pose[:3, :3].T
        + pose[:3, 3]
    )
    grid = np.rint((xyz[:, :2] + ORIGIN) * S).astype(np.int32)
    take = (grid.min(1) >= 0) & (grid.max(1) < DIM) & (xyz[:, 2] > -0.012) & (xyz[:, 2] < 0.44)
    pos = grid[take]
    z = xyz[take, 2]
    im = np.zeros((DIM, DIM, 4), np.uint8)
    # Scatter the highest visible surface. Equal coordinates are resolved in z order.
    order = np.argsort(z, kind="stable")
    rr, cc = pos[order].T
    im[rr, cc, 0] = np.clip(np.rint(860 * z[order]) + 8, 1, 255)
    im[rr, cc, 1:] = image[y[take][order], x[take][order]]
    # Small holes are range sampling gaps. Retain large occlusions.
    filled = cv2.dilate(im, np.ones((3, 3), np.uint8))
    m = im[..., 0] == 0
    im[m] = filled[m]
    im = cv2.GaussianBlur(im, (5, 5), 1.05)
    ycc = cv2.cvtColor(im[..., 1:], cv2.COLOR_RGB2YCrCb)
    im[..., 1] = ycc[..., 0] // 4
    im[..., 2:] = ycc[..., 1:]
    return im


def live(host):
    v = host.views()["agentview"]
    return raster(v.image, v.depth, v.camera.pose, v.camera.fx, v.robot)


def coarse(im):
    return cv2.resize(im, (32, 32), interpolation=cv2.INTER_AREA).astype(np.int16)


def crop(im, p, close):
    x, y = np.rint((np.array(p[:2]) + ORIGIN) * S).astype(int)
    r = min(27 if close else 42, x, y, DIM - 1 - x, DIM - 1 - y)
    if r < 9:
        return None
    return [int(x), int(y)], im[x - r : x + r + 1, y - r : y + r + 1].copy()


def local(im, center, patch, grasp, win=43):
    x, y = center
    r = len(patch) // 2
    i, j = max(x - win - r, 0), max(y - win - r, 0)
    area = im[i : x + win + r + 1, j : y + win + r + 1]
    rsp = cv2.matchTemplate(area, patch, cv2.TM_CCOEFF_NORMED)
    # Prefer correspondences in the same neighbourhood under repeated texture.
    xx, yy = np.ogrid[: rsp.shape[0], : rsp.shape[1]]
    rsp -= np.hypot(xx + i + r - x, yy + j + r - y) * 0.00062
    _, best, _, (b, a) = cv2.minMaxLoc(rsp)
    err = cv2.absdiff(area[a : a + 2 * r + 1, b : b + 2 * r + 1], patch).mean()
    if best < (0.50 if grasp else 0.40) or err > 26:
        return None

    def delta(s, t):
        if not 0 < t < len(s) - 1:
            return 0.0
        d = s[t - 1] - 2 * s[t] + s[t + 1]
        return float(np.clip(0.5 * (s[t - 1] - s[t + 1]) / d, -0.5, 0.5)) if d < -0.0001 else 0.0

    off = (np.array([i + a + r - x + delta(rsp[:, b], a), j + b + r - y + delta(rsp[a], b)])) / S
    rsp[max(0, a - 8) : a + 9, max(0, b - 8) : b + 9] = -1.0
    gap = best - cv2.minMaxLoc(rsp)[1]
    if gap < 0.008 and grasp:
        return None
    return off, float(best - err / 125.0 - 0.4 * max(0, 0.045 - gap))


def fit(im, current, base, patches, steps):
    scene = float(np.abs(base - current).mean())
    if scene > 18:
        return None
    anchors, qualities, skipped = [], [], 0
    for i, center, grasp, patch in patches:
        item = local(im, center, patch, grasp)
        if item is None:
            if grasp:
                return None
            skipped += 1
            continue
        offset, sim = item
        qualities.append(sim)
        anchors.append((i, offset.tolist(), grasp))
    if not any(h for _, _, h in anchors):
        return None
    low = min(qualities)
    rank = (
        0.42 * low
        + 0.58 * float(np.mean(qualities))
        - scene * 0.019
        - steps * 0.00031
        - 0.071 * skipped
    )
    if rank > 0.335:
        return {"anchors": anchors, "rank": round(rank, 5), "sim": round(low, 5)}
    return None


def match(im, instruction, path):
    items = load(path).get(instruction, ())
    current = coarse(im)
    plans = []
    for motion, base, patches, steps in items:
        plan = fit(im, current, base, patches, steps)
        if plan is not None:
            plans.append(dict(plan, motion=motion))
    return sorted(plans, key=lambda p: -p["rank"])


def warp(plan):
    offsets = [(i, shift) for i, shift, _ in plan["anchors"]]
    return align(plan["motion"], offsets, radius=0.077)
