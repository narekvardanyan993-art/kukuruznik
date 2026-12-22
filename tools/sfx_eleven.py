#!/usr/bin/env python3
"""Звуковые эффекты ElevenLabs (подписка Нарека) по списку JSON: [{"name","text","seconds"}].
python3 tools/sfx_eleven.py content/sfx/eleven/<список>.json  → content/sfx/eleven/<name>.mp3
Ключ — только из _private/elevenlabs.key, не печатается и не логируется."""
import json, sys, time, urllib.request, pathlib
ROOT = pathlib.Path(__file__).resolve().parent.parent
def main(p):
    key = (ROOT / "_private/elevenlabs.key").read_text().strip()
    out = ROOT / "content/sfx/eleven"; out.mkdir(parents=True, exist_ok=True)
    for it in json.loads(pathlib.Path(p).read_text()):
        sec = max(0.5, min(22.0, float(it.get("seconds", 2))))
        body = json.dumps({"text": it["text"], "duration_seconds": sec, "prompt_influence": 0.5}).encode()
        req = urllib.request.Request("https://api.elevenlabs.io/v1/sound-generation", data=body,
              headers={"xi-api-key": key, "Content-Type": "application/json", "Accept": "audio/mpeg"})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                (out / f"{it['name']}.mp3").write_bytes(r.read())
            print(f"{it['name']}.mp3 готов ({sec} с)")
        except Exception as e:
            print(f"{it['name']}: ОШИБКА {getattr(e,'code','')} {str(e)[:120]}")
        time.sleep(1)
if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
