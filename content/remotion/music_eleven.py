#!/usr/bin/env python3
"""Музыка для роликов v3d — Eleven Music (/v1/music) на текущем тарифе ElevenLabs (тот же ключ, что у голоса).

  python3 content/remotion/music_eleven.py <имя>            — сделать content/music/<имя>.mp3 из списка TRACKS (есть — пропустить)
  python3 content/remotion/music_eleven.py <имя> --dry-run  — что уйдёт в ElevenLabs, без запроса

Ключ — только _private/elevenlabs.key, читает tools/vo_eleven.read_key (не печатается, не логируется). Нет ключа — выход 2.
Правило v3d (отзыв Нарека 18.11 22:33): музыка обязательна, 100–120 BPM, без вокала; слышна весь ролик (R25 в build.mjs).
Лицензия: Eleven Music на платном тарифе можно ставить в свои ролики и посты. content/music/ в git не идёт.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(REPO, "tools"))
import vo_eleven as V  # noqa: E402  (read_key, api)

MUSIC = os.path.join(REPO, "content", "music")
TRACKS = {
    "pogos-walk-110": {
        "prompt": "Instrumental only, no vocals, no choir, no humming. Warm nostalgic cinematic folk underscore for a short history video about an old stone church, 110 BPM, steady gentle pulse from the first second to the end: "
                  "plucked acoustic guitar and soft piano ostinato, light brushed percussion and shaker on every beat, warm low strings, a quiet kanun-like plucked melody. "
                  "Even energy throughout, no long intro, no silence, no big drops, ends with a soft final chord.",
        "music_length_ms": 30000,
    },
    # V2-C «Живой архив», зима (g-v2-02, 08.12): ностальгия, медленно, без барабанов — план 3–5 с, склейка на долю
    "winter-archive-80": {
        "prompt": "Instrumental only, no vocals, no choir, no humming. Nostalgic, tender winter underscore for a short silent film of old snowy city photographs, 80 BPM, "
                  "soft felt piano melody over warm sustained strings, a quiet celesta or music-box sparkle on the off-beats, very soft low pad; "
                  "gentle steady pulse from the first second (piano on every beat), no drums, no long intro, no silence, no drops, "
                  "the melody rises slightly in the second half and ends with a soft resolved final chord.",
        "music_length_ms": 38000,
    },
    # r28 «Конд» v5b (16.12, «звук как система»): подложка под весь ролик — не сонно (разбор Gemini «засыпает»), но под голос; в паузах её поднимает tools/sound_system.py
    "kond-bed-88": {
        "prompt": "Instrumental only, no vocals, no choir, no humming. Warm, curious, gently moving documentary underscore for a short video about an old mosque in a hillside neighbourhood of Yerevan, 88 BPM, "
                  "soft plucked kanun and pizzicato strings in a light ostinato, a soft hand-drum pulse on every beat, felt piano chords, a warm low cello line; "
                  "hopeful and alive, not sad, not sleepy, leaves space for a narrator; steady from the first second, no long intro, no silence, no drops, "
                  "a small lift in the second half, ends with a soft resolved final chord.",
        "music_length_ms": 31000,
    },
    # r26 «Звартноц» v2 (10.12, отзыв Нарека «слушать не интересно»): документальное напряжение под голос, входит после объявления
    "zvartnots-hall-70": {
        "prompt": "Instrumental only, no vocals, no choir, no humming. Restrained documentary underscore with quiet tension, 70 BPM, "
                  "sparse felt piano notes over a low sustained string drone and a soft warm analog synth pad from the 1980s, a faint ticking pulse; "
                  "melancholic, adult, not sentimental; leaves space for a narrator; slowly builds a little in the middle, "
                  "thins out near the end to a single held piano note and a soft final chord. No drums, no drops, no silence.",
        "music_length_ms": 36000,
    },
    # r27 «МИД» (11.12): говорит само здание — ожидание длиной в 70 лет; тихо, камень, без драмы и без часов (часы — у r22/r25)
    "mid-unfinished-64": {
        "prompt": "Instrumental only, no vocals, no choir, no humming. Quiet, intimate, melancholic chamber underscore for a short film where an old unfinished stone building speaks, 64 BPM, "
                  "a solo cello with long patient phrases over a soft felt piano playing sparse low notes, a very soft warm string pad, the faint resonance of a duduk-like reed far away; "
                  "adult, restrained, slightly hopeful in the middle, leaves space for a narrator; from the first second, no long intro, no drums, no ticking, no drops, "
                  "in the last six seconds it thins to a single held cello note and a soft unresolved final chord.",
        "music_length_ms": 27000,
    },
    # r28 «Улица Арами» (11.12): камни за городом ждут; ветер поля, туф, тихая тревога без драмы; не виолончель r27 и не зал r26
    "arami-stones-72": {
        "prompt": "Instrumental only, no vocals, no choir, no humming. Sparse, open, documentary underscore for a short film about old black and pink tuff stones of demolished houses lying in a field outside the city, 72 BPM, "
                  "a low warm acoustic bass drone, a slow plucked kanun-like motif of four notes repeating with small changes, soft muted piano harmonics, a breathy blul-like wooden flute far away in the second half; "
                  "adult, quiet unease, not sentimental, leaves space for a narrator; from the first second, no long intro, no drums, no ticking, no hiss, no drops, "
                  "in the last five seconds everything stops except one low plucked note and a soft open final chord.",
        "music_length_ms": 27000,
    },
}


def main():
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    dry = "--dry-run" in sys.argv
    if not a or a[0] not in TRACKS:
        print(f"имя трека: {', '.join(TRACKS)}")
        sys.exit(3)
    name = a[0]
    dst = os.path.join(MUSIC, f"{name}.mp3")
    if os.path.exists(dst):
        print(f"уже есть: {os.path.relpath(dst, REPO)}")
        return
    body = {**TRACKS[name], "model_id": "music_v1", "force_instrumental": True}
    if dry:
        print(f"POST /v1/music → {os.path.relpath(dst, REPO)}\n{json.dumps(body, ensure_ascii=False, indent=1)}")
        return
    key = V.read_key()
    if not key:
        V.no_key()
    try:
        data = V.api("POST", "/v1/music?output_format=mp3_44100_128", key, body)
    except RuntimeError as e:
        V.die(str(e).replace(key, "***"))
    os.makedirs(MUSIC, exist_ok=True)
    with open(dst, "wb") as f:
        f.write(data)
    print(f"{os.path.relpath(dst, REPO)}: {len(data)} байт")


if __name__ == "__main__":
    main()
