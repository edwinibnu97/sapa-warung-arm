"""Reset warung scene after v2 crash: cans back to floor arc, arm HOME.

Reads CYBERWAVE_API_KEY.
"""
import sys

sys.path.insert(0, __file__.rsplit("/", 1)[0])

import cw_proxy  # noqa: F401  (patches urllib3 for the egress proxy)
from cyberwave import Cyberwave

DEFAULT_ENV_ID = "3f08fa42-ecc7-47a4-9670-2dd5326f18cb"
SO101_TWIN_ID = "a9649bd2-1145-4b19-910a-5289788e8cc2"
FLOOR = {"Kopi": (0.10, -0.27), "Mie": (0.00, -0.29), "Gula": (-0.10, -0.27)}

cw = Cyberwave(environment_id=DEFAULT_ENV_ID)
arm = cw.twin(twin_id=SO101_TWIN_ID)
twins = {t.name: t for t in cw.twins.list(environment_id=DEFAULT_ENV_ID)}
for name, (x, y) in FLOOR.items():
    t = cw.twin(twin_id=twins[name].uuid)
    try:
        # make sure it is not docked anywhere first
        cw.get_scene(DEFAULT_ENV_ID).undock(twins[name].uuid)
    except Exception as e:
        print(f"undock {name}: {e}")
    t.edit_position(x=x, y=y, z=0.0)
    r = cw.twins.get_raw(twins[name].uuid).model_dump()
    print(f"{name}: pos=({r.get('position_x')}, {r.get('position_y')}, {r.get('position_z')})")
arm.set_joints({"_1": 0.0, "_2": 0.0, "_3": 0.0, "_4": 0.0, "_5": 0.0, "_6": 0.0},
               degrees=True)
print("arm HOME:", arm.get_joints())
print("RESET OK")
cw.disconnect()
