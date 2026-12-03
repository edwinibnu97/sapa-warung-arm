"""Dump SO-101 kinematic chain + prop sizes to JSON for offline FK.

Writes hidden_files/fk_data.json. Reads CYBERWAVE_API_KEY.
"""
import json
import sys

sys.path.insert(0, __file__.rsplit("/", 1)[0])

import cw_proxy  # noqa: F401  (patches urllib3 for the egress proxy)
from cyberwave import Cyberwave

DEFAULT_ENV_ID = "3f08fa42-ecc7-47a4-9670-2dd5326f18cb"
SO101_TWIN_ID = "a9649bd2-1145-4b19-910a-5289788e8cc2"
KOPI_TWIN_ID = "5b3c903c-2708-4d8d-97f6-22f282d48a6d"
KANTONG_TWIN_ID = "f8e5bebf-5cce-4ea5-9149-7bffb60292f9"

cw = Cyberwave(environment_id=DEFAULT_ENV_ID)

raw = cw.twins.get_raw(SO101_TWIN_ID)
us = raw.model_dump().get("universal_schema") or {}
data = {
    "twin_position": [raw.position_x, raw.position_y, raw.position_z],
    "joints": us.get("joints"),
    "links": us.get("links"),
}

for name, tid in (("Kopi", KOPI_TWIN_ID), ("Kantong", KANTONG_TWIN_ID)):
    r = cw.twins.get_raw(tid)
    d = r.model_dump()
    print(f"--- {name} ---")
    print(f"pos=({d.get('position_x')}, {d.get('position_y')}, {d.get('position_z')}) "
          f"scale=({d.get('scale_x')}, {d.get('scale_y')}, {d.get('scale_z')})")
    u = d.get("universal_schema") or {}
    s = json.dumps(u)
    print("schema keys:", sorted(u.keys()))
    print("schema size mentions:", s[:800])

out = __file__.rsplit("/", 1)[0] + "/fk_data.json"
with open(out, "w") as f:
    json.dump(data, f)
print(f"wrote {out}")
print("FK DATA OK")
cw.disconnect()
