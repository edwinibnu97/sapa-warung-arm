"""Offline FK for SO-101 from fk_data.json (URDF-style chain).

T_child = T_parent @ Origin_i @ RotZ(q_i), i = 1..6.
Prints tool (gripper frame) position for HOME and REACH.
"""
import json
import math

import numpy as np

DATA = json.load(open(__file__.rsplit("/", 1)[0] + "/fk_data.json"))


def quat_to_R(q):
    w, x, y, z = q["w"], q["x"], q["y"], q["z"]
    return np.array([
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
    ])


def origin_T(joint):
    p = joint["pose"]["position"]
    T = np.eye(4)
    T[:3, :3] = quat_to_R(joint["pose"]["orientation"])
    T[:3, 3] = [p["x"], p["y"], p["z"]]
    return T


def rotz(a):
    c, s = math.cos(a), math.sin(a)
    T = np.eye(4)
    T[:3, :3] = [[c, -s, 0], [s, c, 0], [0, 0, 1]]
    return T


JOINTS = {j["name"]: j for j in DATA["joints"]}
ORDER = ["_1", "_2", "_3", "_4", "_5", "_6"]


def fk(angles_deg):
    """angles_deg: dict _1.._6 in degrees -> tool position (x, y, z) in world."""
    T = np.eye(4)
    T[:3, 3] = DATA["twin_position"]
    for name in ORDER:
        T = T @ origin_T(JOINTS[name]) @ rotz(math.radians(angles_deg.get(name, 0.0)))
    return T[:3, 3], T


if __name__ == "__main__":
    home = {f"_{i}": 0.0 for i in range(1, 7)}
    pos, T = fk(home)
    print(f"HOME tool pos: x={pos[0]:.3f} y={pos[1]:.3f} z={pos[2]:.3f}")
    reach = {"_1": 0.0, "_2": 45.0, "_3": -35.0, "_4": 50.0, "_5": 0.0, "_6": 0.0}
    pos, T = fk(reach)
    print(f"REACH tool pos: x={pos[0]:.3f} y={pos[1]:.3f} z={pos[2]:.3f}")
    # reach radius in XY + how far down can it go? try a "down" pose
    down = {"_1": 0.0, "_2": 80.0, "_3": -60.0, "_4": 40.0, "_5": 0.0, "_6": 0.0}
    pos, T = fk(down)
    print(f"DOWN-ish tool pos: x={pos[0]:.3f} y={pos[1]:.3f} z={pos[2]:.3f}")
    # max horizontal reach: straight forward
    fwd = {"_1": 0.0, "_2": 90.0, "_3": 0.0, "_4": 0.0, "_5": 0.0, "_6": 0.0}
    pos, T = fk(fwd)
    print(f"FWD90 tool pos: x={pos[0]:.3f} y={pos[1]:.3f} z={pos[2]:.3f}")
