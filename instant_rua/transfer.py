"""Estimate image shifts, then lift them to the original contact planes."""

import math

import cv2
import numpy as np

from .library import _features, _register, load


def shift(im, patch, uv, pick):
    x, y = uv
    r = len(patch) // 2
    x0, y0 = max(0, x - r - 23), max(0, y - r - 23)
    if r < 4 or patch[:, :, 0].std() < 3:
        return None
    area = im[y0 : y + r + 24, x0 : x + r + 24]
    score = cv2.matchTemplate(area, patch, cv2.TM_CCOEFF_NORMED)
    _, best, _, (a, b) = cv2.minMaxLoc(score)
    err = cv2.absdiff(area[b : b + 2 * r + 1, a : a + 2 * r + 1], patch).mean()
    if best < (0.72 if pick else 0.57) or err > 23:
        return None

    def offset(arr, k):
        if k == 0 or k + 1 >= len(arr):
            return 0.0
        h = arr[k - 1] - 2 * arr[k] + arr[k + 1]
        return float(np.clip(0.5 * (arr[k - 1] - arr[k + 1]) / h, -0.5, 0.5)) if h < -0.001 else 0.0

    du = 2 * (x0 + a + r - x + offset(score[b], a))
    dv = 2 * (y0 + b + r - y + offset(score[:, a], b))
    score[max(0, b - 6) : b + 7, max(0, a - 6) : a + 7] = -1
    gap = best - cv2.minMaxLoc(score)[1]
    if (pick and gap < 0.014) or max(abs(du), abs(dv)) >= 45:
        return None
    return [du, dv], float(best - err / 128.0 - 0.03 * math.hypot(du, dv) / 24)


def fit(im, current, base, patches, steps):
    diff = float(np.abs(base - current).mean())
    if diff > 14:
        return None
    quality, anchors = [], []
    for i, pos, grasp, patch in patches:
        pair = shift(im, patch, pos, grasp)
        if pair is None:
            return None
        delta, score = pair
        quality.append(score)
        anchors.append((i, pos, list(map(float, delta)), grasp))
    if not quality:
        return None
    low = min(quality)
    rank = 0.48 * low + 0.52 * float(np.mean(quality)) - diff * 0.013 - steps * 0.00031
    if rank > 0.435:
        return {"anchors": anchors, "rank": round(rank, 5), "sim": round(low, 5)}
    return None


def match(rgb, instruction, path):
    items = load(path).get(instruction.lower().strip(" ."), ())
    if not items:
        return []
    im, current = _features(rgb)
    plans = []
    for motion, base, patches, steps in items:
        plan = fit(im, current, base, patches, steps)
        if plan is not None:
            plans.append(dict(plan, motion=motion))
    return sorted(plans, key=lambda p: -p["rank"])


def register(robot, plan):
    p = {**plan, "anchors": [a[:3] for a in plan["anchors"]]}
    return _register(robot, p)
