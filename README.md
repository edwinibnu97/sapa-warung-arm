# SapaWarung Arm — voice-controlled robot arm for Indonesian warung

A **Cyberwave Builders Program Cohort 3 (Simulation track)** project: a
SO-101 robot arm in a browser simulation that listens to spoken Bahasa
Indonesia orders and picks the goods into a shopping bag — built for small
Indonesian shops (*warung*).

> "Ambil kopi" → the arm picks the Kopi can and bags it.
> "Masukkan mie ke kantong" → the Mie can goes into the bag.
> "Ambil gula" → same for Gula.

Demo video: https://youtu.be/x6H41tB-b6o

## How it works

```
voice (Bahasa Indonesia) ──▶ STT (Voxtral Mini) ──▶ intent (keyword parser)
        ──▶ offline IK (damped least squares) ──▶ SO-101 via Cyberwave SDK
        ──▶ dock can to gripper → lift → drop in Kantong → undock
```

- **Simulation:** Cyberwave Playground (free kinematic sim, 0 credits).
  MuJoCo is not used — the cans need a "Fix simulation" collision setup
  before MuJoCo will start this scene.
- **Arm:** SO-101 (`the-robot-studio/so101`), joints `_1`..`_6`
  (joint `_6` is the gripper, −10°..100°).
- **Scene:** 3 cans (Kopi / Mie / Gula, 10 cm cylinders) in an arc in front
  of the arm + an open carton box (Kantong). All positions verified by
  joint readback + forward kinematics to ≤0.1 mm.
- **Grasp:** Playground is kinematic, so items don't follow the gripper by
  themselves — the can is `scene.dock()`-ed to the gripper link on close
  and `scene.undock()`-ed + repositioned into the bag on open.

## Files

| File | What it does |
|---|---|
| `voice_loop.py` | The voice loop: WAV → STT → intent → pick-and-place |
| `warung_demo.py` | Scripted demo: bags all 3 items without voice |
| `ik.py` | Numeric IK (DLS over joints `_1`..`_4`), gripper-down scoring |
| `fk.py` + `fk_data.json` | Offline forward kinematics from the twin's URDF schema |
| `dump_fk.py` | Dumps the FK chain from a twin's universal schema |
| `reset_scene.py` | Puts the cans back on the floor arc, arm to HOME |
| `stt_test.py` | One-shot STT test for a WAV file |
| `cw_proxy.py` | Egress-proxy patch for the SDK (no-op without `HTTPS_PROXY`) |
| `audio/` | Test voice commands (Indonesian TTS, 16 kHz mono WAV) |

## Setup

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export CYBERWAVE_API_KEY="cw_..."   # Profile → Access in the Cyberwave dashboard
```

Set your own workspace IDs in `warung_demo.py` / `voice_loop.py`
(`DEFAULT_ENV_ID`, `SO101_TWIN_ID`) and build the scene (3 cylinders at
scale 0.05 + 1 open-carton-box) — or recreate it with the asset UUIDs in
`dump_fk.py` / the README of the build log.

## Run

```bash
# scripted demo (no voice)
python warung_demo.py

# voice loop (uses the test recordings in audio/)
python voice_loop.py
python voice_loop.py mie_kantong.wav   # single command

# reset the scene
python reset_scene.py
```

## Verified results (4 Dec 2026)

| Check | Result |
|---|---|
| Demo v2, 3/3 items bagged, positions match IK targets | ✅ |
| Visual check in dashboard (after hard reload) | ✅ 3 cans upright inside Kantong |
| Voice: "ambil kopi" → Kopi bagged | ✅ |
| Voice: "masukkan mie ke kantong" → Mie bagged | ✅ |
| Voice: "ambil gula" → Gula bagged | ✅ |
| Credits used | 0 (Playground only) |

## Honest notes (things that didn't work as documented)

- **Whisper Large V3 / Turbo do not work on this account** (HTTP 400/500
  from the model-run endpoint), so STT is **Voxtral Mini Transcribe**,
  which transcribed both test commands correctly.
- **All Gemini models return HTTP 402**
  (`marketplace_subscription_suspended`) on this account, so intent
  parsing is a keyword parser with aliases (`mi`/`mie`, `indomie`, …)
  instead of an LLM. The menu is 3 items, so this is deterministic.
- `arm.get_joints()` returns **radians** while `set_joints(..., degrees=True)`
  takes degrees — convert readbacks before any FK/reporting.
- `twins.list()` returns bare schemas with no `edit_*` methods; use
  `cw.twin(twin_id=...)` for a live twin.
- `edit_scale()` does not stick — set scale at `twins.create()` time.
- The dashboard sim can show a **stale scene** — hard-reload the editor
  before trusting what you see.

## License

MIT — see `LICENSE`.
