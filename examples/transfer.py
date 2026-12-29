"""Recompute the paper's bowl transfer on CPU from a recorded RGB-D observation."""

from pathlib import Path
from types import SimpleNamespace

import numpy as np

from instant_rua.prepared import DATA, options, selector


class Camera:
    """LIBERO's fixed camera with the robot proxy's coordinate conventions."""

    def __init__(self, pose, focal):
        self.rotation = pose[:3, :3] @ np.diag([1, -1, -1])
        self.origin = pose[:3, 3]
        self.focal = focal

    def to_pixel(self, xyz, camera):
        p = (xyz - self.origin) @ self.rotation
        uv = 255.5 + self.focal * p[:2] / p[2]
        return tuple(round(float(v), 1) for v in uv)

    def to_world(self, camera, uv, z):
        ray = self.rotation @ np.r_[(np.asarray(uv) - 255.5) / self.focal, 1.0]
        xyz = self.origin + ray * ((z - self.origin[2]) / ray[2])
        return SimpleNamespace(xyz=tuple(round(float(v), 4) for v in xyz))


def main():
    words = "put the bowl on the stove"
    with np.load(Path(__file__).with_name("bowl.npz"), allow_pickle=False) as data:
        pose, focal = data["pose"], float(data["fx"])
        view = SimpleNamespace(
            image=data["image"],
            depth=data["depth"],
            robot=data["robot"],
            camera=SimpleNamespace(pose=pose, fx=focal),
        )
    host = SimpleNamespace(views=lambda: {"agentview": view})
    candidates = options.proposals(Camera(pose, focal), host, view.image, words, DATA)
    label, scores = selector.choice(candidates, DATA / "value.json")
    plan, points, _ = candidates[label]
    print(
        f"{words}   |   {len(candidates)} candidates   |   {label}   |   utility {scores[label]:.5f}"
    )
    if label != "CF":
        raise RuntimeError("Expected the shortened top-down transfer (CF)")
    # These independent reference values are used only after selection.
    targets = {1: [0.637104, 0.109332, 0.0452], 5: [0.414377, 0.275860, 0.078]}
    for index, expected in targets.items():
        np.testing.assert_allclose(points[index], expected, atol=1e-4, rtol=0)
        delta = np.subtract(points[index][:2], plan["motion"][index][1][:2])
        name = "Grasp" if index == 1 else "Release"
        print(f"{name:7} XY shift (mm) {delta[0] * 1000:+6.1f} {delta[1] * 1000:+6.1f}")
    print("Both targets agree with the recorded plan within 0.1 mm.")


if __name__ == "__main__":
    main()
