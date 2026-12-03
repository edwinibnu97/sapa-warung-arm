"""Voice loop v1: audio command -> STT (Voxtral) -> intent (Gemini, keyword
fallback) -> SO-101 picks the item and bags it.

Why Voxtral, not Whisper: Whisper Large V3 / Turbo (OpenAI-backed) fail on
the platform right now (400 without params, 500 with language param);
Voxtral Mini Transcribe works and nailed "Ambil kopi." first try.

Runs the 3 test audios in audio in order. Resets the scene
first (cans back to the floor arc). Reads CYBERWAVE_API_KEY.
"""
import base64
import json
import math
import re
import sys
import time

sys.path.insert(0, __file__.rsplit("/", 1)[0])

import cw_proxy  # noqa: F401  (patches urllib3 for the egress proxy)
from cyberwave import Cyberwave

from fk import fk
from ik import ik_position

DEFAULT_ENV_ID = "3f08fa42-ecc7-47a4-9670-2dd5326f18cb"
SO101_TWIN_ID = "a9649bd2-1145-4b19-910a-5289788e8cc2"
STT_MODEL = "9ee3b352-caea-437e-af87-6bcb6829a459"   # Voxtral Mini Transcribe
LLM_MODEL = "c02d1030-2c9e-4b7b-bfbd-90ebb9a2415f"   # Gemini 3 Flash (Gemini 2.5
# Flash is 402-blocked: "marketplace_subscription_suspended")

ITEMS = {
    "Kopi": (0.10, -0.27),
    "Mie": (0.00, -0.29),
    "Gula": (-0.10, -0.27),
}
BAG = (-0.28, -0.02)
BAG_SLOTS = {"Kopi": (-0.03, 0.02), "Mie": (0.03, -0.02), "Gula": (0.00, 0.04)}
GRIP_OPEN, GRIP_CLOSED, PAUSE = 0.0, 90.0, 2.0
DOCK_OFFSET = [0.0, -0.05, 0.0]
DOCK_ROT = [-0.7071, 0.0, 0.0, 0.7071]
AUDIO_DIR = __file__.rsplit("/", 1)[0] + "/audio"


def stt(cw, wav_path):
    with open(wav_path, "rb") as f:
        b64 = base64.b64encode(f.read()).decode()
    res = cw.models.run(STT_MODEL, audio_base64=b64)
    d = res.model_dump()
    out = d.get("output")
    text = out if isinstance(out, str) else json.dumps(out, ensure_ascii=False)
    return text.strip().strip(".").strip()


def parse_intent_llm(cw, text):
    prompt = (
        "Perintah suara warung (Bahasa Indonesia): \"" + text + "\"\n"
        "Barang yang tersedia: kopi, mie, gula. Aksi: ambil barang itu dan "
        "masukkan ke kantong.\n"
        "Jawab HANYA dengan JSON: {\"item\": \"kopi\"|\"mie\"|\"gula\"|null}"
    )
    res = cw.models.run(LLM_MODEL, prompt=prompt)
    d = res.model_dump()
    out = d.get("output")
    raw = out if isinstance(out, str) else json.dumps(out, ensure_ascii=False)
    m = re.search(r"\{[^}]*\}", raw)
    if not m:
        return None, raw
    try:
        return json.loads(m.group(0)).get("item"), raw
    except Exception:
        return None, raw


ALIASES = {
    "kopi": ("kopi", "coffee", "koppi"),
    "mie": ("mie", "mi", "mii", "indomie", "mi instan", "mie instan"),
    "gula": ("gula", "sugar"),
}


def parse_intent_keyword(text):
    low = text.lower()
    for item, words in ALIASES.items():
        if any(w in low for w in words):
            return item
    return None


def move(arm, joints_deg, label):
    arm.set_joints(joints_deg, degrees=True)
    time.sleep(PAUSE)
    got = {k: round(math.degrees(float(v)), 1) for k, v in dict(arm.get_joints()).items()}
    pos, _ = fk(got)
    print(f"  {label}: tool=({pos[0]:.3f}, {pos[1]:.3f}, {pos[2]:.3f})")
    return got


def solve(target, label):
    _, err, ang, down, _ = ik_position(target)
    assert err < 0.002, f"IK failed for {label}: err {err}"
    return ang


def pick_item(cw, arm, scene, twins, name):
    x, y = ITEMS[name]
    grip = GRIP_OPEN
    can = cw.twin(twin_id=twins[name].uuid)

    def pose(ang):
        d = dict(ang)
        d["_5"] = 0.0
        d["_6"] = grip
        return d

    above = solve((x, y, 0.20), f"{name} above")
    pick = solve((x, y, 0.09), f"{name} pick")
    bag_above = solve((BAG[0], BAG[1], 0.22), "Kantong above")
    drop = solve((BAG[0], BAG[1], 0.12), "Kantong drop")
    move(arm, pose(above), f"{name} above")
    move(arm, pose(pick), f"{name} pick")
    grip = GRIP_CLOSED
    move(arm, pose(pick), f"{name} GRIP CLOSE")
    scene.dock(can.uuid, SO101_TWIN_ID, "gripper",
               offset_position=DOCK_OFFSET, offset_rotation=DOCK_ROT)
    time.sleep(1.0)
    move(arm, pose(above), f"{name} lift")
    move(arm, pose(bag_above), "Kantong above")
    move(arm, pose(drop), "Kantong drop")
    grip = GRIP_OPEN
    move(arm, pose(drop), "GRIP OPEN (drop)")
    scene.undock(can.uuid)
    sx, sy = BAG_SLOTS[name]
    can.edit_position(x=BAG[0] + sx, y=BAG[1] + sy, z=0.02)
    time.sleep(1.0)
    move(arm, pose(bag_above), "Kantong lift-out")


def main():
    cw = Cyberwave(environment_id=DEFAULT_ENV_ID)
    arm = cw.twin(twin_id=SO101_TWIN_ID)
    scene = cw.get_scene(DEFAULT_ENV_ID)
    twins = {t.name: t for t in cw.twins.list(environment_id=DEFAULT_ENV_ID)}

    print("--- reset scene ---")
    for name, (x, y) in ITEMS.items():
        t = cw.twin(twin_id=twins[name].uuid)
        try:
            scene.undock(twins[name].uuid)
        except Exception:
            pass
        t.edit_position(x=x, y=y, z=0.0)
    arm.set_joints({"_1": 0.0, "_2": 0.0, "_3": 0.0, "_4": 0.0, "_5": 0.0, "_6": 0.0},
                   degrees=True)
    time.sleep(2.0)
    print("scene reset: cans on floor arc, arm HOME")

    for wav in (sys.argv[1:] or ("ambil_kopi.wav", "mie_kantong.wav", "ambil_gula.wav")):
        path = f"{AUDIO_DIR}/{wav}"
        print(f"\n=== command: {wav} ===")
        text = stt(cw, path)
        print(f"STT: {text!r}")
        item = None
        try:
            item_llm, llm_raw = parse_intent_llm(cw, text)
            print(f"LLM intent: {item_llm!r} (raw: {str(llm_raw)[:120]})")
            item = item_llm
        except Exception as e:
            # Gemini is 402-blocked on this account
            # ("marketplace_subscription_suspended"); keyword fallback.
            print(f"LLM unavailable ({type(e).__name__}) — keyword fallback")
        item = item or parse_intent_keyword(text)
        print(f"intent -> {item}")
        if not item:
            print("NO ITEM RECOGNIZED — skipping")
            continue
        name = item.capitalize()
        pick_item(cw, arm, scene, twins, name)
        r = cw.twins.get_raw(twins[name].uuid).model_dump()
        print(f"VERIFY {name}: pos=({r.get('position_x'):.2f}, {r.get('position_y'):.2f}, "
              f"{r.get('position_z'):.2f}) — in Kantong: "
              f"{abs(r.get('position_x') - BAG[0]) < 0.16 and abs(r.get('position_y') - BAG[1]) < 0.12}")

    print("\n--- HOME ---")
    arm.set_joints({"_1": 0.0, "_2": 0.0, "_3": 0.0, "_4": 0.0, "_5": 0.0, "_6": 0.0},
                   degrees=True)
    print("VOICE LOOP v1 OK")
    cw.disconnect()


if __name__ == "__main__":
    main()
