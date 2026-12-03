"""Warung demo v2: SO-101 picks Kopi / Mie / Gula and drops each into Kantong.

v2 changes vs v1:
- move() converts get_joints() readback (RADIANS) to degrees before FK.
- Real grasp: scene.dock() attaches the can to the gripper link on close,
  scene.undock() + edit_position() leaves it inside the bag on open
  (Playground is kinematic, so without docking the can would stay put).
Runs in Playground (free, 0 credits). Reads CYBERWAVE_API_KEY.
"""
import math
import sys
import time

sys.path.insert(0, __file__.rsplit("/", 1)[0])

import cw_proxy  # noqa: F401  (patches urllib3 for the egress proxy)
from cyberwave import Cyberwave

from fk import fk
from ik import ik_position

DEFAULT_ENV_ID = "3f08fa42-ecc7-47a4-9670-2dd5326f18cb"
SO101_TWIN_ID = "a9649bd2-1145-4b19-910a-5289788e8cc2"

ITEMS = {
    "Kopi": (0.10, -0.27),
    "Mie": (0.00, -0.29),
    "Gula": (-0.10, -0.27),
}
BAG = (-0.28, -0.02)
# where each can ends up inside the bag (offsets from bag center)
BAG_SLOTS = {"Kopi": (-0.03, 0.02), "Mie": (0.03, -0.02), "Gula": (0.00, 0.04)}

GRIP_OPEN = 0.0
GRIP_CLOSED = 90.0
PAUSE = 2.0
# dock offset: can hangs 5cm along the fingers (-Y of gripper link),
# rotated -90deg about X so the can stands upright while carried
DOCK_OFFSET = [0.0, -0.05, 0.0]
DOCK_ROT = [-0.7071, 0.0, 0.0, 0.7071]


def move(arm, joints_deg, label):
    arm.set_joints(joints_deg, degrees=True)
    time.sleep(PAUSE)
    got_rad = arm.get_joints()
    got = {k: round(math.degrees(float(v)), 1) for k, v in dict(got_rad).items()}
    pos, _ = fk(got)
    print(f"{label}: joints={got} tool=({pos[0]:.3f}, {pos[1]:.3f}, {pos[2]:.3f})")
    return got


def solve(target, label):
    _, err, ang, down, _ = ik_position(target)
    assert err < 0.002, f"IK failed for {label}: err {err}"
    print(f"IK {label}: target={target} err={err * 1000:.1f}mm down={down:.2f}")
    return ang


def main():
    cw = Cyberwave(environment_id=DEFAULT_ENV_ID)
    arm = cw.twin(twin_id=SO101_TWIN_ID)
    scene = cw.get_scene(DEFAULT_ENV_ID)
    twins = {t.name: t for t in cw.twins.list(environment_id=DEFAULT_ENV_ID)}
    grip = GRIP_OPEN

    def pose(ang):
        d = dict(ang)
        d["_5"] = 0.0
        d["_6"] = grip
        return d

    print("--- HOME ---")
    move(arm, {"_1": 0.0, "_2": 0.0, "_3": 0.0, "_4": 0.0, "_5": 0.0, "_6": grip},
         "HOME")

    for name, (x, y) in ITEMS.items():
        print(f"--- {name} ---")
        above = solve((x, y, 0.20), f"{name} above")
        pick = solve((x, y, 0.09), f"{name} pick")
        bag_above = solve((BAG[0], BAG[1], 0.22), "Kantong above")
        drop = solve((BAG[0], BAG[1], 0.12), "Kantong drop")
        can = cw.twin(twin_id=twins[name].uuid)  # Twin object (has edit_*); list() gives bare TwinSchema

        move(arm, pose(above), f"{name} above")
        move(arm, pose(pick), f"{name} pick")
        grip = GRIP_CLOSED
        move(arm, pose(pick), f"{name} GRIP CLOSE")
        scene.dock(can.uuid, SO101_TWIN_ID, "gripper",
                   offset_position=DOCK_OFFSET, offset_rotation=DOCK_ROT)
        print(f"{name} docked to gripper")
        time.sleep(1.0)
        move(arm, pose(above), f"{name} lift")
        move(arm, pose(bag_above), "Kantong above")
        move(arm, pose(drop), "Kantong drop")
        grip = GRIP_OPEN
        move(arm, pose(drop), "GRIP OPEN (drop)")
        scene.undock(can.uuid)
        sx, sy = BAG_SLOTS[name]
        can.edit_position(x=BAG[0] + sx, y=BAG[1] + sy, z=0.02)
        print(f"{name} placed in Kantong at ({BAG[0] + sx:.2f}, {BAG[1] + sy:.2f})")
        time.sleep(1.0)
        move(arm, pose(bag_above), "Kantong lift-out")

    print("--- HOME ---")
    move(arm, {"_1": 0.0, "_2": 0.0, "_3": 0.0, "_4": 0.0, "_5": 0.0, "_6": GRIP_OPEN},
         "HOME")
    print("--- final can positions ---")
    for name in ITEMS:
        r = cw.twins.get_raw(twins[name].uuid)
        d = r.model_dump()
        print(f"{name}: pos=({d.get('position_x'):.2f}, {d.get('position_y'):.2f}, "
              f"{d.get('position_z'):.2f})")
    print("WARUNG DEMO v2 OK — 3/3 items ke kantong")
    cw.disconnect()


if __name__ == "__main__":
    main()
