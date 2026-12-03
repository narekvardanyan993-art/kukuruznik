#!/usr/bin/env python3
"""Сборка ролика-образца для заведения (не музей: закон музейных роликов здесь не действует,
музейный путь tools/build_video.py и content/remotion/ не трогается).

  python3 tools/build.py scenes/A.json            полная сборка + проверки (код 1 — красная проверка)
  python3 tools/build.py scenes/A.json --stills 0.5,2,4   кадры на просмотр → out/<имя>-stills.jpg (без видео)
  python3 tools/build.py scenes/A.json --audio-only        пересвести звук к уже собранной картинке
  python3 tools/build.py scenes/A.json --check-only        только проверки готового out/<имя>.mp4

Результат: out/<имя>.mp4 (1080×1920, 60 к/с, H.264 + AAC, −14 LUFS), <имя>-cover.jpg, <имя>-sheet.jpg,
<имя>-phone.mp4 (≤ 15 МБ), <имя>-check.json. Временное — out/.tmp/.
"""
import json, os, re, subprocess, sys, shutil

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
REPO = os.path.abspath(os.path.join(ROOT, "..", "..", ".."))
sys.path.insert(0, HERE)
from compile import compile_scene, SFX  # noqa: E402

FF = os.path.join(REPO, "_bin", "ffmpeg")
FP = os.path.join(REPO, "_bin", "ffprobe")
OUT = os.path.join(ROOT, "out")
TMP = os.path.join(OUT, ".tmp")
RENDER = os.path.join(ROOT, "remotion", "render.mjs")
SR = 48000
TARGET_LUFS, TARGET_TP = -14.0, -1.5
PHONE_MB = 15.0


def run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if r.returncode:
        print(r.stdout[-3000:], r.stderr[-3000:])
        raise SystemExit(f"ошибка: {' '.join(cmd[:3])} … (код {r.returncode})")
    return r


def node(args):
    env = dict(os.environ, PATH=os.path.join(REPO, "_bin") + os.pathsep + os.environ.get("PATH", ""))
    p = subprocess.run(["node", RENDER] + args, env=env, cwd=os.path.join(ROOT, "remotion"))
    if p.returncode:
        raise SystemExit("рендер упал")


def dur_of(f):
    return float(run([FP, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f]).stdout.strip())


def repo(p):
    return os.path.join(REPO, p)


# ---------- звук ----------
def voice_pieces(sc, shots):
    """Голос режется по паузам (vo.cuts) и каждая фраза встаёт в начало своего плана + lead."""
    V = sc.get("voice")
    if not V:
        return []
    f = repo(V["file"])
    total = dur_of(f)
    edges = [0.0] + V["cuts"] + [total]
    out = []
    for s in shots:
        if "vo" not in s:
            continue
        k = s["vo"]
        a, b = edges[k], edges[k + 1]
        lead = V.get("first_lead", V["lead"]) if s["at"] == 0 else V["lead"]
        at = s["at"] + lead
        if at + (b - a) > s["at"] + s["dur"] - 0.1:
            raise SystemExit(f"фраза {k} ({b - a:.2f} с) не влезает в план {s['at']:.2f}+{s['dur']:.2f} — добавить долю плану")
        out.append({"k": k, "from": a, "to": b, "at": at})
    return out


def mix(sc, shots, events, dur, wav):
    """music (с приглушением под голосом) + голос по фразам + звуки событий → loudnorm −14 LUFS, пик −1,5 dBTP."""
    M = sc["music"]
    ins, flt = [], []
    ins += ["-ss", str(M.get("offset", 0)), "-t", f"{dur + 0.2:.3f}", "-i", repo(M["file"])]
    fo = M.get("fade_out", 1.5)
    flt.append(f"[0:a]aresample={SR},aformat=channel_layouts=stereo,volume={M.get('db', -10)}dB,"
               f"afade=t=in:d={M.get('fade_in', 0.1)},afade=t=out:st={dur - fo:.3f}:d={fo},atrim=0:{dur:.3f}[mus]")
    n = 1
    vo = voice_pieces(sc, shots)
    vlabels = []
    if vo:
        for p in vo:
            ins += ["-i", repo(sc["voice"]["file"])]
            d = int(round(p["at"] * 1000))
            flt.append(f"[{n}:a]atrim={p['from']:.3f}:{p['to']:.3f},asetpts=PTS-STARTPTS,aresample={SR},aformat=channel_layouts=stereo,"
                       f"afade=t=in:d=0.02,afade=t=out:st={max(0, p['to'] - p['from'] - 0.04):.3f}:d=0.04,adelay={d}|{d}[v{n}]")
            vlabels.append(f"[v{n}]")
            n += 1
        flt.append(f"{''.join(vlabels)}amix=inputs={len(vlabels)}:normalize=0,apad=whole_dur={dur:.3f},atrim=0:{dur:.3f},"
                   f"highpass=f=70,acompressor=threshold=-20dB:ratio=2.5:attack=8:release=120,asplit=3[voice][vside][vstem]")
        flt.append("[mus][vside]sidechaincompress=threshold=0.02:ratio=8:attack=25:release=380:makeup=1[musd]")
    else:
        flt.append("[mus]anull[musd]")
    slabels = []
    for e in events:
        fn, db = SFX[e["type"]]
        if vo and any(p["at"] - 0.1 <= e["t"] <= p["at"] + (p["to"] - p["from"]) for p in vo):
            db = min(db, -25)          # под голосом звуки тише
        ins += ["-i", os.path.join(REPO, "content", "sfx", fn)]
        d = int(round(e["t"] * 1000))
        flt.append(f"[{n}:a]aresample={SR},aformat=channel_layouts=stereo,lowpass=f=7000,volume={db}dB,adelay={d}|{d}[s{n}]")
        slabels.append(f"[s{n}]")
        n += 1
    flt.append(f"{''.join(slabels)}amix=inputs={len(slabels)}:normalize=0,apad=whole_dur={dur:.3f},atrim=0:{dur:.3f}[sfx]")
    parts = "[musd][sfx]" + ("[voice]" if vo else "")
    k = 3 if vo else 2
    flt.append(f"{parts}amix=inputs={k}:normalize=0,atrim=0:{dur:.3f}[pre]")
    pre = os.path.join(TMP, os.path.basename(wav).replace(".wav", "-pre.wav"))
    stems = []
    cmd = [FF, "-y", "-hide_banner"] + ins + ["-filter_complex", ";".join(flt), "-map", "[pre]", "-ar", str(SR), pre]
    if vo:   # стемы для замера «голос над музыкой»
        flt2 = flt + ["[vstem]anull[vs]"]
        cmd = [FF, "-y", "-hide_banner"] + ins + ["-filter_complex", ";".join(flt2).replace("[musd][sfx][voice]amix", "[musd]asplit=2[musd1][mstem];[musd1][sfx][voice]amix"),
                                                   "-map", "[pre]", "-ar", str(SR), pre,
                                                   "-map", "[mstem]", "-ar", str(SR), pre.replace("-pre.wav", "-music.wav"),
                                                   "-map", "[vs]", "-ar", str(SR), pre.replace("-pre.wav", "-voice.wav")]
        stems = [pre.replace("-pre.wav", "-music.wav"), pre.replace("-pre.wav", "-voice.wav")]
    run(cmd)
    # громкость: два прохода loudnorm (линейно) → −14 LUFS, пик −1,5 dBTP
    r = run([FF, "-hide_banner", "-i", pre, "-af", f"loudnorm=I={TARGET_LUFS}:TP={TARGET_TP}:LRA=11:print_format=json", "-f", "null", "-"])
    m = json.loads(r.stderr[r.stderr.rindex("{"):r.stderr.rindex("}") + 1])
    run([FF, "-y", "-hide_banner", "-i", pre, "-af",
         f"loudnorm=I={TARGET_LUFS}:TP={TARGET_TP}:LRA=11:measured_I={m['input_i']}:measured_TP={m['input_tp']}:"
         f"measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true,"
         f"alimiter=limit={10 ** ((TARGET_TP - 0.3) / 20):.4f}:level=disabled,aresample={SR},aformat=sample_fmts=s16:channel_layouts=stereo",
         "-ar", str(SR), "-ac", "2", wav])
    return vo, stems


# ---------- обложка, лист, телефон ----------
def frame_at(mp4, t, out, w=None):
    vf = ["-vf", f"scale={w}:-2:flags=lanczos"] if w else []
    run([FF, "-y", "-hide_banner", "-ss", f"{t:.3f}", "-i", mp4, "-frames:v", "1"] + vf + ["-q:v", "2", out])


def sheet(mp4, dur, out):
    from PIL import Image, ImageDraw
    ts = [round(x * 1.0 + 0.5, 2) for x in range(int(dur))]
    tiles = []
    for t in ts:
        f = os.path.join(TMP, f"sheet-{t:.2f}.jpg")
        frame_at(mp4, t, f, 360)
        tiles.append((t, Image.open(f).convert("RGB")))
    cols = 5
    tw, th = tiles[0][1].size
    rows = (len(tiles) + cols - 1) // cols
    S = Image.new("RGB", (cols * (tw + 12) + 12, rows * (th + 46) + 12), "#efe8de")
    d = ImageDraw.Draw(S)
    for i, (t, im) in enumerate(tiles):
        x, y = 12 + (i % cols) * (tw + 12), 12 + (i // cols) * (th + 46)
        S.paste(im, (x, y))
        d.text((x + 4, y + th + 8), f"{t:.1f} s", fill="#2a1e17")
    S.save(out, quality=88)


def phone(mp4, dur, out):
    """Копия для телефона ≤ 15 МБ: та же 1080×1920 60 к/с, два прохода x264 под целевой размер."""
    audio_k = 160
    vk = int((PHONE_MB * 0.86 * 8 * 1024) / dur - audio_k)
    vk = min(vk, 9000)
    log = os.path.join(TMP, os.path.basename(out) + "-2pass")
    base = [FF, "-y", "-hide_banner", "-i", mp4, "-c:v", "libx264", "-preset", "slow", "-profile:v", "high", "-pix_fmt", "yuv420p",
            "-b:v", f"{vk}k", "-maxrate", f"{int(vk * 1.6)}k", "-bufsize", f"{vk * 2}k", "-passlogfile", log,
            "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709"]
    run(base + ["-pass", "1", "-an", "-f", "mp4", os.devnull])
    run(base + ["-pass", "2", "-c:a", "aac", "-b:a", f"{audio_k}k", "-movflags", "+faststart", out])
    return os.path.getsize(out) / 1024 / 1024


def main():
    a = sys.argv[1:]
    scp = os.path.abspath(a[0])
    sc = json.load(open(scp))
    name = sc["name"]
    os.makedirs(TMP, exist_ok=True)
    run([sys.executable, os.path.join(HERE, "prep.py")])
    props, events, shots, _ = compile_scene(sc)
    dur = props["dur"]
    pj = os.path.join(TMP, f"{name}-props.json")
    json.dump(props, open(pj, "w"), ensure_ascii=False)
    json.dump({"events": events, "shots": [{k: s[k] for k in ("kind", "at", "dur")} for s in shots]},
              open(os.path.join(OUT, f"{name}-events.json"), "w"), ensure_ascii=False, indent=1)

    if "--stills" in a:
        ts = a[a.index("--stills") + 1]
        d = os.path.join(TMP, f"{name}-stills")
        if os.path.isdir(d):
            shutil.move(d, d + "-prev-" + str(int(os.path.getmtime(d))))
        node([pj, "--stills", ts, d])
        from PIL import Image, ImageDraw
        fs = sorted(os.listdir(d))
        ims = [Image.open(os.path.join(d, f)) for f in fs]
        w = 432
        S = Image.new("RGB", (len(ims) * (w + 10) + 10, int(w * 16 / 9) + 50), "#ddd")
        dr = ImageDraw.Draw(S)
        for i, (f, im) in enumerate(zip(fs, ims)):
            im = im.resize((w, int(w * 16 / 9)))
            S.paste(im, (10 + i * (w + 10), 10))
            dr.text((14 + i * (w + 10), int(w * 16 / 9) + 20), f, fill="black")
        S.save(os.path.join(OUT, f"{name}-stills.jpg"), quality=85)
        print("кадры:", os.path.join(OUT, f"{name}-stills.jpg"))
        return

    mp4 = os.path.join(OUT, f"{name}.mp4")
    silent = os.path.join(TMP, f"{name}-video.mp4")
    if "--check-only" not in a:
        if "--audio-only" not in a or not os.path.exists(silent):
            node([pj, silent] + (["--concurrency", a[a.index("--concurrency") + 1]] if "--concurrency" in a else []))
        wav = os.path.join(TMP, f"{name}-mix.wav")
        vo, stems = mix(sc, shots, events, dur, wav)
        json.dump({"voice": vo, "stems": stems}, open(os.path.join(TMP, f"{name}-audio.json"), "w"))
        run([FF, "-y", "-hide_banner", "-i", silent, "-i", wav, "-map", "0:v", "-map", "1:a", "-c:v", "copy",
             "-c:a", "aac", "-b:a", "256k", "-ar", str(SR), "-shortest", "-movflags", "+faststart", mp4])
        frame_at(mp4, sc.get("cover_t", 1.5), os.path.join(OUT, f"{name}-cover.jpg"))
        sheet(mp4, dur, os.path.join(OUT, f"{name}-sheet.jpg"))
        mb = phone(mp4, dur, os.path.join(OUT, f"{name}-phone.mp4"))
        print(f"телефон: {mb:.1f} МБ")
        # проверка безопасного кадра: тот же ролик только с текстом, чёрным по белому, 20 к/с
        ap = dict(props, audit=True, fps=20)
        apj = os.path.join(TMP, f"{name}-audit-props.json")
        json.dump(ap, open(apj, "w"), ensure_ascii=False)
        node([apj, os.path.join(TMP, f"{name}-audit.mp4"), "--crf", "12"])
    rc = subprocess.run([sys.executable, os.path.join(HERE, "check.py"), scp]).returncode
    sys.exit(rc)


if __name__ == "__main__":
    main()
