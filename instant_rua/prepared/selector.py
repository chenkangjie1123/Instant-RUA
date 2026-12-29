"""Evaluate the frozen ExtraTrees selector without importing scikit-learn."""

import json
from functools import lru_cache
from statistics import fmean

import numpy as np


@lru_cache(maxsize=2)
def forest(path):
    return json.loads(path.read_text())["trees"]


def expected(features, trees):
    """The original estimator compares float32 features to float64 thresholds."""
    x = np.asarray(features, np.float32)

    def predict(tree):
        node = 0
        while tree[node][0] >= 0:
            feature, threshold, left, right = tree[node]
            node = left if float(x[feature]) <= threshold else right
        return tree[node][1]

    return fmean(map(predict, trees))


def choice(options, path):
    trees = forest(path)
    scores = {key: expected(feat, trees) for key, (_, _, feat) in options.items()}
    return max(scores, key=scores.get), scores
