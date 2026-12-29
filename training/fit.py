"""Rebuild the prepared controller's selector from recorded training feedback."""

import argparse
import gzip
import json
from pathlib import Path

import numpy as np
from sklearn.ensemble import ExtraTreesRegressor

HERE = Path(__file__).resolve().parent


def export(tree):
    nodes = []
    for i, left in enumerate(tree.children_left):
        if left < 0:
            nodes.append([-1, round(float(tree.value[i, 0, 0]), 8)])
        else:
            nodes.append(
                [
                    int(tree.feature[i]),
                    round(float(tree.threshold[i]), 8),
                    int(left),
                    int(tree.children_right[i]),
                ]
            )
    return nodes


def fit():
    with gzip.open(HERE / "feedback.csv.gz", "rt") as file:
        rows = np.loadtxt(file, delimiter=",", skiprows=1)
    success, steps, budget, seconds = rows[:, :4].T
    cost = 0.19 * steps / budget + 0.035 * np.minimum(seconds / 7, 1)
    model = ExtraTreesRegressor(
        n_estimators=128,
        max_depth=11,
        min_samples_leaf=2,
        max_features=0.76,
        random_state=210213,
        n_jobs=2,
    )
    model.fit(rows[:, 4:], success - cost)
    return [export(est.tree_) for est in model.estimators_]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path, help="Write a new model instead of checking the bundled one."
    )
    args = parser.parse_args()
    trees = fit()
    if args.output:
        with args.output.open("x") as file:
            json.dump({"trees": trees}, file, separators=(",", ":"))
    else:
        reference = HERE.parent / "instant_rua" / "prepared" / "data" / "value.json"
        if json.loads(reference.read_text())["trees"] != trees:
            raise SystemExit(
                "The tree parameters differ. Check the versions in training/README.md."
            )
        print(f"All {len(trees)} trees match the bundled selector.")
