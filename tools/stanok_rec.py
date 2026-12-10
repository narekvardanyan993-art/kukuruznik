#!/usr/bin/env python3
"""stanok rec — ролики кадров здания для листов «до / после» (e2.0.93, 93-pogos-alive: «ролики до/после каждого кадра»).

  python3 tools/stanok.py rec tests/<slug> [--frames 0,5] [--states day,night] [--dur 12] [--tilt 0.9,0.6,6] [--query break=life-enter]
        [--url https://chka.am/beta/tests/<slug>-e2/] [--tag after] [--out DIR]

Каждый кадр: вход в кадр (страница открывается на нём, ?f=N), наклон по кругу (как рукой), состояния по очереди равными долями (day, sunset, night, rain, snow).
Телефон 390×844 ×2, виртуальное время (tools/record_site.mjs, Chrome с GPU), 24 к/с → OUT/<tag>_<кадр>.mp4. Без --url страница собирается
из tests/<slug> во временную папку и отдаётся своим сервером с Range (без Range ролик героя не перематывается, lessons §4); с --url —
пишется как есть (например, бета, которую смотрел Нарек, — это «до»). Кадры jpg — во временной папке вне репозитория, после mp4 убираются.
"""
import http.server
import json
import os
import shutil
import subprocess
import tempfile
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATE_JS = {
    'day': "e.setWx('none'); e.setTod('day');",
    'sunset': "e.setWx('none'); e.setTod('sunset');",
    'night': "e.setWx('none'); e.setTod('night');",
    'rain': "e.setTod('day'); e.setWx('rain');",
    'snow': "e.setTod('day'); e.setWx('snow');",
}


class _Range(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send_head(self):
        rg = self.headers.get('Range')
        path = self.translate_path(self.path)
        if os.path.isdir(path):
            path = os.path.join(path, 'index.html')
        if not rg or not os.path.isfile(path):
            return super().send_head()
        size = os.path.getsize(path)
        a, _, b = rg.replace('bytes=', '').partition('-')
        a = int(a or 0)
        b = min(int(b), size - 1) if b else size - 1
        f = open(path, 'rb')
        f.seek(a)
        self.send_response(206)
        self.send_header('Content-Type', self.guess_type(path))
        self.send_header('Content-Range', 'bytes %d-%d/%d' % (a, b, size))
        self.send_header('Accept-Ranges', 'bytes')
        self.send_header('Content-Length', str(b - a + 1))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self._left = b - a + 1
        return f

    def copyfile(self, src, dst):
        left = getattr(self, '_left', None)
        if left is None:
            return super().copyfile(src, dst)
        while left > 0:
            buf = src.read(min(65536, left))
            if not buf:
                break
            dst.write(buf)
            left -= len(buf)


def serve(site):
    h = lambda *a, **k: _Range(*a, directory=str(site), **k)     # noqa: E731
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, 'http://127.0.0.1:%d' % srv.server_address[1]


def rec(bdir, opt, build_fn, frames_n, ffmpeg):
    out = Path(opt.get('out') or (ROOT / 'report' / 'rec' / Path(bdir).name))
    out.mkdir(parents=True, exist_ok=True)
    tag = opt.get('tag', 'after' if not opt.get('url') else 'before')
    frames = [int(x) for x in opt['frames'].split(',')] if opt.get('frames') else list(range(frames_n))
    states = opt.get('states', 'day,night').split(',')
    dur = float(opt.get('dur', 12))
    tilt = [float(x) for x in opt.get('tilt', '0.9,0.6,6').split(',')]
    srv = None
    if opt.get('url'):
        base = opt['url']
    else:
        site = Path(tempfile.mkdtemp(prefix='stanok-rec-site-'))
        page = build_fn(bdir, site, quiet=True)
        srv, origin = serve(site)
        base = '%s/%s/' % (origin, page.strip('/'))
    q = 'ui=0' + ('&' + opt['query'].lstrip('?&') if opt.get('query') else '')
    url = base + ('&' if '?' in base else '?') + q
    made, probs = [], []
    try:
        for i in frames:
            seg = dur / len(states)
            steps = [{'t': 0, 'js': STATE_JS[states[0]]}]
            steps += [{'t': round(k * seg, 2), 'js': STATE_JS[s]} for k, s in enumerate(states) if k]
            tmp = Path(tempfile.mkdtemp(prefix='stanok-rec-'))
            scen = tmp / 'scen.json'
            scen.write_text(json.dumps({'fps': 24, 'w': 780, 'h': 1688, 'dur': dur, 'tilt': tilt, 'steps': steps}), encoding='utf-8')
            r = subprocess.run(['node', str(ROOT / 'tools' / 'record_site.mjs'), url + '&f=%d' % i, str(tmp / 'f'), str(scen)], capture_output=True, text=True, timeout=1500)
            if r.returncode != 0 or not list((tmp / 'f').glob('*.jpg')):
                probs.append('кадр %d: запись не вышла: %s' % (i, (r.stdout + r.stderr).strip()[-300:]))
                continue
            mp4 = out / ('%s_%d.mp4' % (tag, i))
            e = subprocess.run([ffmpeg, '-v', 'error', '-y', '-framerate', '24', '-i', str(tmp / 'f' / 'f%05d.jpg'), '-vf', 'scale=540:-2',
                                '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '23', str(mp4)], capture_output=True, text=True)
            if e.returncode:
                probs.append('кадр %d: mp4 не собрался: %s' % (i, e.stderr.strip()[-200:]))
            else:
                made.append(mp4.name)
                shutil.copy(tmp / 'f' / 'record.json', out / ('%s_%d.json' % (tag, i)))
            shutil.rmtree(tmp, ignore_errors=True)
    finally:
        if srv:
            srv.shutdown()
    print('ролики (%s): %s' % (out, ', '.join(made) or 'нет'))
    for p in probs:
        print('  - ' + p)
    return 1 if probs else 0
