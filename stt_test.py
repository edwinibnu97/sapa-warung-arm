"""STT test: send one WAV to Whisper Large V3 (cloud) via cw.models.run.

Prints the full result shape + extracted transcript.
Reads CYBERWAVE_API_KEY. Usage: stt_test.py <wav-path>
"""
import base64
import json
import sys

sys.path.insert(0, __file__.rsplit("/", 1)[0])

import cw_proxy  # noqa: F401  (patches urllib3 for the egress proxy)
from cyberwave import Cyberwave

WHISPER_LARGE_V3 = "5b2f38f1-6795-4c47-b42e-dbe6ddcc619e"

wav_path = sys.argv[1]
with open(wav_path, "rb") as f:
    b64 = base64.b64encode(f.read()).decode()

cw = Cyberwave(environment_id="3f08fa42-ecc7-47a4-9670-2dd5326f18cb")
print(f"running Whisper on {wav_path} ({len(b64)} b64 chars)...")
res = cw.models.run(WHISPER_LARGE_V3, audio_base64=b64, params={"language": "id"})
print("result type:", type(res).__name__)
try:
    print(json.dumps(res.model_dump(), indent=2, default=str)[:3000])
except Exception:
    print(repr(res)[:3000])
print("STT TEST OK")
cw.disconnect()
