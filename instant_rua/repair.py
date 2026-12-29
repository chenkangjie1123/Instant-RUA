"""Closed-loop execution of contact-localized action sequences."""

import numpy as np


def execute(robot, plan, points, instruction, note):
    holding = False
    cmd = plan["motion"]
    for i, c in enumerate(cmd):
        if c[0] == "goto":
            pitch, yaw, roll = c[2]
            goal = points[i]
            # Keep a vertical descent when possible, reduce stretch before high lifts.
            if np.hypot(*goal[:2]) > 0.715:
                for angle in dict.fromkeys((pitch, 80.0, 72.0, 64.0, 57.0, 49.0)):
                    if robot.goto(goal, pitch=angle, yaw=yaw, roll=roll, dry_run=True).ok:
                        pitch = angle
                        break
            ans = robot.goto(goal, pitch=pitch, yaw=yaw, roll=roll, grip=c[3], speed=c[4])
            if c[3] is not None:
                holding = False
            if not ans.ok:
                note("interrupted", i, ans)
                delta = np.subtract(ans.at, goal)
                if np.linalg.norm(delta) > 0.009:
                    close = (
                        i + 1 < len(cmd) and cmd[i + 1][0] == "gripper" and cmd[i + 1][1] <= 0.05
                    )
                    # A vertical stop can be an early contact on the grasped part.
                    if close and -0.012 < delta[2] < 0.046 and np.hypot(*delta[:2]) < 0.024:
                        note("early contact", np.round(delta, 3))
                    elif (
                        holding
                        and delta[2] > -0.012
                        and np.hypot(*delta[:2]) < 0.022
                        and delta[2] < 0.05
                    ):
                        note("supported payload")
                    elif i + 1 < len(cmd) and cmd[i + 1][0] == "goto":
                        note("next taught correction")
                    else:
                        return "blocked"
        elif c[0] == "gripper":
            ans = robot.gripper(c[1])
            note("grip", i, ans)
            holding = c[1] <= 0.05
            if holding and not ans.holding:
                return "missed"
        elif c[0] == "wait":
            robot.wait(c[1])
        else:
            raise ValueError(c[0])
    if holding and len(points) > 1 and ("put" in instruction or "place" in instruction):
        seq = list(points.values())
        if seq[-1][2] + 0.02 < seq[-2][2]:
            robot.gripper("open")
            robot.goto(by=(0, 0, 0.067))
    return "transferred"
