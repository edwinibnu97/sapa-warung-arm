"""Numeric IK for SO-101 (offline, from fk_data.json).

- Prints each joint's rotation-axis direction at HOME (checks planarity).
- Prints tool-frame axes at HOME (finds the gripper's forward axis).
- ik_position(target, seed): damped least-squares over _1.._4 for a 3D
  target; tries several seeds, scores by position error + gripper-down
  alignment, returns best (degrees) or None.
"""
import math

import numpy as np

from fk import fk, JOINTS, ORDER, origin_T, rotz

BASE = np.array([0.0, -0.03, 0.0])


def full_fk(angles_deg):
    """Return full 4x4 tool transform."""
    T = np.eye(4)
    T[:3, 3] = BASE
    for name in ORDER:
        T = T @ origin_T(JOINTS[name]) @ rotz(math.radians(angles_deg.get(name, 0.0)))
    return T


def joint_axes_home():
    T = np.eye(4)
    T[:3, 3] = BASE
    print("joint rotation axes at HOME (world frame):")
    for name in ORDER:
        T = T @ origin_T(JOINTS[name])
        axis = T[:3, :3] @ np.array([0.0, 0.0, 1.0])
        print(f"  {name}: axis=({axis[0]:+.2f}, {axis[1]:+.2f}, {axis[2]:+.2f})")
        T = T @ rotz(0.0)


def tool_axes(angles_deg):
    T = full_fk(angles_deg)
    R = T[:3, :3]
    return {ax: R[:, i] for i, ax in enumerate("XYZ")}


def ik_position(target, seed_list=None, iters=200):
    target = np.asarray(target, dtype=float)
    if seed_list is None:
        seed_list = [
            {"_1": 0.0, "_2": 80.0, "_3": -60.0, "_4": 40.0},
            {"_1": 0.0, "_2": 45.0, "_3": -35.0, "_4": 50.0},
            {"_1": 0.0, "_2": 100.0, "_3": -80.0, "_4": 20.0},
            {"_1": 0.0, "_2": 60.0, "_3": -20.0, "_4": 70.0},
        ]
    limits = {n: (math.degrees(JOINTS[n]["limits"]["lower"]),
                  math.degrees(JOINTS[n]["limits"]["upper"])) for n in ORDER[:4]}
    best = None
    for seed in seed_list:
        q = np.array([seed.get(n, 0.0) for n in ORDER[:4]], dtype=float)
        for _ in range(iters):
            ang = {n: float(v) for n, v in zip(ORDER[:4], q)}
            ang.update({"_5": 0.0, "_6": 0.0})
            pos, _ = fk(ang)
            err = target - pos
            if np.linalg.norm(err) < 1e-4:
                break
            J = np.zeros((3, 4))
            for j in range(4):
                dq = np.array(q, dtype=float)
                dq[j] += 0.5
                a2 = {n: float(v) for n, v in zip(ORDER[:4], dq)}
                a2.update({"_5": 0.0, "_6": 0.0})
                p2, _ = fk(a2)
                J[:, j] = (p2 - pos) / math.radians(0.5)
            lam = 1e-4
            dq = J.T @ np.linalg.solve(J @ J.T + lam * np.eye(3), err)
            q = q + np.degrees(dq)
            q = np.array([min(max(q[i], limits[ORDER[i]][0]), limits[ORDER[i]][1])
                          for i in range(4)])
        ang = {n: float(v) for n, v in zip(ORDER[:4], q)}
        ang.update({"_5": 0.0, "_6": 0.0})
        pos, _ = fk(ang)
        err = float(np.linalg.norm(target - pos))
        axes = tool_axes(ang)
        # Fingers point along tool local -Y (jaw collision at y=-0.054).
        # Top-down grasp => local Y points UP (+Z world).
        down_score = float(axes["Y"][2])  # want +1.0
        score = err - 0.05 * max(down_score, 0.0)
        if best is None or score < best[0]:
            best = (score, err, dict(ang), down_score, pos)
    return best


if __name__ == "__main__":
    joint_axes_home()
    print()
    home = {f"_{i}": 0.0 for i in range(1, 7)}
    axes = tool_axes(home)
    for ax, v in axes.items():
        print(f"HOME tool local {ax} in world: ({v[0]:+.2f}, {v[1]:+.2f}, {v[2]:+.2f})")
    print()
    for label, tgt in (("Kopi above", (0.10, -0.27, 0.20)),
                       ("Kopi pick", (0.10, -0.27, 0.09)),
                       ("Mie above", (0.00, -0.29, 0.20)),
                       ("Mie pick", (0.00, -0.29, 0.09)),
                       ("Gula above", (-0.10, -0.27, 0.20)),
                       ("Gula pick", (-0.10, -0.27, 0.09)),
                       ("Kantong above", (-0.28, -0.02, 0.22)),
                       ("Kantong drop", (-0.28, -0.02, 0.12))):
        score, err, ang, down, pos = ik_position(tgt)
        print(f"{label}: target={tgt} err={err*1000:.1f}mm down={down:.2f} "
              f"joints={ {k: round(v, 1) for k, v in ang.items()} } "
              f"fk_pos=({pos[0]:.3f}, {pos[1]:.3f}, {pos[2]:.3f})")
