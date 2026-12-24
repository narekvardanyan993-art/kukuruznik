#!/usr/bin/env python3
"""Станок: герои и шоу кадра из роликов Veo (docs/STANOK.md §4.5, §4.6; шаг S5). Образцы — pogos-petros/build/scripts/fix15.py (spatch)
и bshow25.py: всё, что там делалось одноразовым скриптом, здесь — шаг станка для любого здания.

  actor — ролик героя Veo → вырезка-окно кадра, совмещение с рисунком (контуры + ECC), маска (где ролик отличается от рисунка или
          от пустого кадра), тон к рисунку, вариант по времени суток или погоде → vid_*.mp4 + .webm + _mask.png в frames/ и запись в
          building.e2.json (effects.actors). Ролик ухода + ролик возврата Flow «первый кадр = пусто, последний = рисунок»: возврат
          играется ВПЕРЁД (урок 13.11: задом наперёд герой «идёт задом»).
  show  — шоу кадра «до и после»: оригинальный ролик-снос (уже с отмоткой, --baked) или ролик Veo «было → стало» (станок сам печёт
          вперёд–пауза–назад) + герой кадра: старый герой стирается, новый вставляется (уход до сноса, возврат после отмотки),
          маска «ролик ≠ рисунок», show.dur / video.t / tod / cam пересчитываются по длине ролика. mp4 и webm кодируются частями в
          переднем плане (фоновые процессы в VM гибнут): части без потерь → склейка → сжатие → файл встаёт на место целиком.

Гейты (у каждого есть красный случай, tools/test_stanok_p4_tail.py):
  окно вылезло за кадр · ролик не совпал с рисунком · герой идёт задом (возврат = уход задом наперёд; ролик в шоу идёт против своего
  хода) · скачок героя на стыке > 3 px · петля со швом · герой ушёл и не вернулся · тайминги json ≠ длине ролика (G14).

Код ничего не рисует: только переносит и смешивает пиксели роликов Veo и рисунка. Цвета внутри — BGR (как у OpenCV)."""
import datetime
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

import stanok_insert as si
import stanok_schema

ROOT = Path(__file__).resolve().parent.parent
F32 = np.float32
CFG = 'building.e2.json'
ALIGN_MIN = 0.25        # совпадение контуров ролика с вырезкой рисунка: меньше — не тот ролик или не то окно
SEAM_MAX_PX = 3.0       # скачок героя на стыке «рисунок ↔ ролик» и на шве петли, пикселей кадра
SEAM_SEARCH = 8
HERO_THR = 28           # пиксель героя: отличие от пустого кадра (уровни 0..255) — как bshow25
MIRROR_MAX = 10.0       # возврат считается «уходом задом наперёд», если под героем кадры совпадают точнее этого (уровни)
TIMING_TOL_S = 0.06     # тайминги json против длины ролика: полтора кадра при 24 к/с
PART_FRAMES = 300       # кадров в одной части кодирования


class ActorError(SystemExit):
    def __init__(self, msg, who='actor'):
        super().__init__('ОШИБКА %s: %s' % (who, msg))


def sha(data):
    return hashlib.sha256(data).hexdigest()


def ffmpeg():
    for p in (os.environ.get('CHKA_FFMPEG'), shutil.which('ffmpeg'), ROOT / 'node_modules' / 'ffmpeg-static' / 'ffmpeg'):
        if p and Path(p).is_file():
            return str(p)
    raise ActorError('нет ffmpeg (ни в PATH, ни в node_modules/ffmpeg-static, ни в CHKA_FFMPEG) — ролик не закодировать', 'кодирование')


def passthrough_flag(version_text):
    """Флаг «кадры как есть»: `-fps_mode` есть с ffmpeg 5.1, в 4.x — только `-vsync`. Версия не опознана → новый флаг."""
    import re
    m = re.search(r'ffmpeg version \D*(\d+)\.(\d+)', version_text or '')
    if m and (int(m.group(1)), int(m.group(2))) < (5, 1):
        return '-vsync'
    return '-fps_mode'


_PASS = {}


def passthrough_args():
    exe = ffmpeg()
    if exe not in _PASS:
        r = subprocess.run([exe, '-version'], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        _PASS[exe] = [passthrough_flag(r.stdout.decode('utf-8', 'replace')), 'passthrough']
    return _PASS[exe]


# ---------------------------------------------------------------- цвет: точный пересчёт BGR ↔ YUV 4:2:0 в самом станке
# Быстрый путь ffmpeg «bgr24 → yuv420p» темнит кадр на ~3 уровня (замер 15.11: −3,1 / −1,2 / −3,3 по B, G, R), а пометка bt709 без
# пересчёта матрицы красит ролик иначе, чем рисунок. Поэтому станок считает YUV сам (BT.709, узкий диапазон — как помечен файл:
# браузер с пометкой и браузер, который угадывает матрицу по размеру кадра, покажут один и тот же цвет) и читает ролики тоже сам:
# по пометке файла, без пометки — BT.601 (так читались все прежние ролики Погоса). ffmpeg только сжимает готовые YUV.
MATRIX = {'bt709': (0.2126, 0.0722), 'bt601': (0.299, 0.114)}
OUT_MATRIX = 'bt709'
COLOR_TAGS = ['-color_range', 'tv', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709']


def bgr_to_i420(f, matrix=OUT_MATRIX):
    """Кадр BGR uint8 (чётные стороны) → байты yuv420p (узкий диапазон)."""
    kr, kb = MATRIX[matrix]
    x = f.astype(F32)
    b, g, r = x[..., 0], x[..., 1], x[..., 2]
    y = kr * r + (1 - kr - kb) * g + kb * b
    H, W = y.shape
    cb = ((b - y) / (2 * (1 - kb)) * (224.0 / 255.0) + 128.0).reshape(H // 2, 2, W // 2, 2).mean((1, 3))
    cr = ((r - y) / (2 * (1 - kr)) * (224.0 / 255.0) + 128.0).reshape(H // 2, 2, W // 2, 2).mean((1, 3))
    q = lambda a: np.clip(np.rint(a), 0, 255).astype(np.uint8).tobytes()
    return q(y * (219.0 / 255.0) + 16.0) + q(cb) + q(cr)


def i420_to_bgr(buf, W, H, matrix='bt601', full=False):
    """Байты yuv420p → кадр BGR uint8. full — полный диапазон (yuvj420p)."""
    kr, kb = MATRIX[matrix]
    a = np.frombuffer(buf, np.uint8)
    y = a[:W * H].reshape(H, W).astype(F32)
    cw, ch = W // 2, H // 2
    cb = cv2.resize(a[W * H:W * H + cw * ch].reshape(ch, cw).astype(F32), (W, H), interpolation=cv2.INTER_LINEAR) - 128.0
    cr = cv2.resize(a[W * H + cw * ch:W * H + 2 * cw * ch].reshape(ch, cw).astype(F32), (W, H), interpolation=cv2.INTER_LINEAR) - 128.0
    if not full:
        y, cb, cr = (y - 16.0) * (255.0 / 219.0), cb * (255.0 / 224.0), cr * (255.0 / 224.0)
    r = y + 2 * (1 - kr) * cr
    b = y + 2 * (1 - kb) * cb
    g = (y - kr * r - kb * b) / (1 - kr - kb)
    return np.clip(np.rint(np.dstack([b, g, r])), 0, 255).astype(np.uint8)


class Reader:
    """Чтение ролика кадр за кадром с точным цветом (вместо cv2.VideoCapture, который пометку матрицы не читает): ffmpeg отдаёт YUV
    как есть, BGR считает станок. read() → (ок, кадр BGR), grab() → пропустить кадр, release()."""

    def __init__(self, path):
        self.path = str(path)
        vi = video_info(path)
        self.fps, self.n = vi['fps'] or 24.0, vi['frames']
        W, H = vi['size']
        self.W, self.H = W // 2 * 2, H // 2 * 2
        r = subprocess.run([ffmpeg(), '-hide_banner', '-i', self.path], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        line = next((l for l in r.stderr.decode('utf-8', 'replace').splitlines() if 'Video:' in l), '')
        self.matrix = 'bt709' if 'bt709' in line else 'bt601'
        self.full = 'yuvj' in line or '(pc' in line
        vf = [] if (self.W, self.H) == (W, H) else ['-vf', 'crop=%d:%d:0:0' % (self.W, self.H)]
        self.size = self.W * self.H * 3 // 2
        self.p = subprocess.Popen([ffmpeg(), '-v', 'error', '-i', self.path, '-an'] + vf + passthrough_args() + ['-f', 'rawvideo',
                                  '-pix_fmt', 'yuvj420p' if self.full else 'yuv420p', '-'], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)

    def _raw(self):
        if self.p is None:
            return None
        buf = self.p.stdout.read(self.size)
        return buf if len(buf) == self.size else None

    def grab(self):
        return self._raw() is not None

    def read(self):
        buf = self._raw()
        if buf is None:
            return False, None
        return True, i420_to_bgr(buf, self.W, self.H, self.matrix, self.full)

    def release(self):
        if self.p is not None:
            self.p.stdout.close()
            self.p.kill()
            self.p.wait()
            self.p = None


# ---------------------------------------------------------------- чтение
def read_clip(path, seg=None, who='actor'):
    """Все кадры ролика (BGR) и fps. seg = (с0, с1) — только этот отрезок."""
    if not Path(path).is_file():
        raise ActorError('нет ролика %s' % path, who)
    cap = Reader(path)
    fps = cap.fps
    out = []
    while True:
        ok, f = cap.read()
        if not ok:
            break
        out.append(f)
    cap.release()
    if seg:
        out = out[int(round(seg[0] * fps)):int(round(seg[1] * fps))]
    if len(out) < 2:
        raise ActorError('ролик %s не читается или пуст (кадров: %d)' % (path, len(out)), who)
    return out, float(fps)


def video_info(path):
    cap = cv2.VideoCapture(str(path))
    r = {'fps': cap.get(cv2.CAP_PROP_FPS) or 0.0, 'frames': int(cap.get(cv2.CAP_PROP_FRAME_COUNT)), 'size': [int(cap.get(3)), int(cap.get(4))]}
    cap.release()
    r['len_s'] = r['frames'] / r['fps'] if r['fps'] else 0.0
    return r


def imread(path):
    a = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if a is None:
        a = np.array(Image.open(path).convert('RGB'))[..., ::-1].copy()
    return a


def load_cfg(bdir):
    p = si.bpath(bdir) / CFG
    if not p.is_file():
        raise ActorError('нет %s (сначала stanok init / migrate)' % p, 'настройки')
    return json.loads(p.read_text(encoding='utf-8')), p


def check_cfg(bdir, cfg, files_dir=None):
    """Проверка новых настроек здания по схеме ДО записи. Готовое здание (настройки на диске проходят строгую проверку) — строго:
    любая ошибка — «ОШИБКА building.json: …». Здание в работе (на диске ещё не хватает переводов, неба, второй изюминки — так выглядит
    здание на шагах S2–S7) — проверка черновика: ключи, типы, диапазоны строги, правила полноты — замечания (возвращаются списком).
    Шаг станка не может сделать готовое здание неготовым и не может записать неизвестный ключ."""
    try:
        stanok_schema.resolve(json.loads(json.dumps(cfg)), files_dir)
        return []
    except SystemExit as e:
        strict = e
    p = si.bpath(bdir) / CFG
    try:
        stanok_schema.resolve(json.loads(p.read_text(encoding='utf-8')), files_dir)
    except SystemExit:
        return stanok_schema.resolve_draft(json.loads(json.dumps(cfg)))[2]
    raise strict


def save_cfg(bdir, cfg, files_dir=None):
    """Запись настроек здания ТОЛЬКО через схему: сначала проверка (ошибка — «ОШИБКА building.json: …», на диск ничего не пишется)."""
    check_cfg(bdir, cfg, files_dir)
    p = si.bpath(bdir) / CFG
    tmp = p.with_suffix('.json.tmp')
    tmp.write_text(json.dumps(cfg, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    os.replace(tmp, p)
    return p


def frame_cfg(cfg, name, who='actor'):
    f = next((q for q in cfg.get('frames', []) if q.get('name') == name), None)
    if f is None:
        raise ActorError('в настройках нет кадра %s (есть: %s)' % (name, ', '.join(q.get('name', '?') for q in cfg.get('frames', []))), who)
    return f


def parse_window(text, W, H, who='actor'):
    """--window: пиксели кадра «x,y,w,h» или доли «u0,v0,u1,v1» (все ≤ 1). Возвращает (x0, y0, x1, y1) в пикселях кадра.
    Гейт «окно вылезло за кадр»: окно обязано лежать в кадре целиком — за краем кадра рисунка нет, совмещать ролик не с чем."""
    v = [float(x) for x in str(text).replace(';', ',').split(',') if x.strip() != '']
    if len(v) != 4:
        raise ActorError('--window: нужно четыре числа (пиксели x,y,w,h или доли u0,v0,u1,v1), получено «%s»' % text, who)
    if max(v) <= 1.0:
        x0, y0, x1, y1 = v[0] * W, v[1] * H, v[2] * W, v[3] * H
    else:
        x0, y0, x1, y1 = v[0], v[1], v[0] + v[2], v[1] + v[3]
    x0, y0, x1, y1 = int(round(x0)), int(round(y0)), int(round(x1)), int(round(y1))
    if x0 < 0 or y0 < 0 or x1 > W or y1 > H:
        raise ActorError('окно вылезло за кадр: %d,%d … %d,%d при кадре %d×%d — сдвинь окно внутрь (герой уходит «за край» окном, прижатым '
                         'к краю кадра, а не за ним)' % (x0, y0, x1, y1, W, H), who)
    if x1 - x0 < 16 or y1 - y0 < 16:
        raise ActorError('окно слишком маленькое или перевёрнуто: %d×%d' % (x1 - x0, y1 - y0), who)
    return x0, y0, x1, y1


# ---------------------------------------------------------------- герой: совмещение, тон, маска
def edge_ramp(h, w, e, free=(False, False, False, False)):
    """Мягкий край окна шириной e. free = (слева, сверху, справа, снизу): сторона прижата к краю кадра — спада нет, герой уходит за край сам."""
    e = max(2, min(e, h // 3, w // 3))
    r = np.linspace(0, 1, e).astype(F32)
    m = np.ones((h, w), F32)
    if not free[0]:
        m[:, :e] *= r[None]
    if not free[1]:
        m[:e] *= r[:, None]
    if not free[2]:
        m[:, -e:] *= r[::-1][None]
    if not free[3]:
        m[-e:] *= r[::-1][:, None]
    return m


def seam_shift(a, b, mask=None, search=SEAM_SEARCH):
    """На сколько пикселей b сдвинут относительно a (целый сдвиг с наименьшей разницей яркости под маской) и разница при нём.
    Возвращает (dx, dy, разница при лучшем сдвиге, разница без сдвига)."""
    ga = cv2.cvtColor(a, cv2.COLOR_BGR2GRAY).astype(F32) if a.ndim == 3 else a.astype(F32)
    gb = cv2.cvtColor(b, cv2.COLOR_BGR2GRAY).astype(F32) if b.ndim == 3 else b.astype(F32)
    H, W = ga.shape
    m = np.ones((H, W), F32) if mask is None else (mask > 0.5).astype(F32)
    s = search
    if H <= 2 * s + 4 or W <= 2 * s + 4:
        return 0, 0, 0.0, 0.0
    A, M = ga[s:H - s, s:W - s], m[s:H - s, s:W - s]
    n = float(M.sum())
    if n < 40:
        return 0, 0, 0.0, 0.0
    best, zero = (1e9, 0, 0), 0.0
    for dy in range(-s, s + 1):
        for dx in range(-s, s + 1):
            d = float((np.abs(A - gb[s + dy:H - s + dy, s + dx:W - s + dx]) * M).sum()) / n
            if dx == 0 and dy == 0:
                zero = d
            if d < best[0] - 1e-6 or (abs(d - best[0]) <= 1e-6 and dx * dx + dy * dy < best[1] ** 2 + best[2] ** 2):
                best = (d, dx, dy)
    if zero - best[0] < 0.5:                                      # сдвиг ничего не выигрывает — его нет (ровное место)
        return 0, 0, zero, zero
    return best[1], best[2], best[0], zero


class Hero:
    """Ролик героя, совмещённый с окном рисунка: кадры WG (uint8, размер окна), маски AL (0..1), тон gain, пустой кадр empty."""

    def __init__(self, clip, dwin, anchor='first', empty='last', edge=None, who='actor', what='ролик героя', post_shift=None, thr=HERO_THR):
        wh, ww = dwin.shape[:2]
        d8 = np.clip(dwin, 0, 255).astype(np.uint8)
        ai = 0 if anchor == 'first' else len(clip) - 1
        tm, cc, Wm = si.locate(clip[ai], d8)
        if tm < ALIGN_MIN:
            raise ActorError('%s не совпал с вырезкой рисунка (совпадение контуров %.2f < %.2f): не тот ролик, не то окно или Veo '
                             'перерисовал сцену — вход Veo обязан быть точной вырезкой окна' % (what, tm, ALIGN_MIN), who)
        self.tm, self.cc, self.Wm = tm, cc, Wm
        self.WG = [cv2.warpAffine(f, Wm, (ww, wh), flags=cv2.INTER_AREA | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE) for f in clip]
        if post_shift:                                           # тестовый ключ красного случая: ролик лёг со сдвигом
            self.WG = [np.ascontiguousarray(_shift(g, *post_shift)) for g in self.WG]
        self.anchor = ai
        self.empty = None if empty == 'drawing' else self.WG[-1 if empty == 'last' else 0].astype(F32)
        self.gain = np.clip(np.median(dwin.reshape(-1, 3), 0) / np.maximum(np.median(self.WG[ai].reshape(-1, 3), 0), 1), 0.85, 1.15).astype(F32)
        self.edge = edge if edge is not None else np.ones((wh, ww), F32)
        self.dwin, self.thr = dwin.astype(F32), thr
        self.AL = [self._alpha(k) for k in range(len(self.WG))]

    def _alpha(self, k):
        g = self.WG[k].astype(F32)
        ref = self.empty if self.empty is not None else self.dwin
        dm = (np.abs(g - ref).max(-1) > self.thr).astype(np.uint8)
        dm = cv2.dilate(cv2.morphologyEx(dm, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)), np.ones((7, 7), np.uint8))
        return np.clip(cv2.GaussianBlur(dm.astype(F32), (0, 0), 2.5) * 1.4, 0, 1) * self.edge

    def toned(self, k):
        return np.clip(self.WG[k].astype(F32) * self.gain, 0, 255)

    def area(self, k):
        return int((self.AL[k] > 0.5).sum())

    def over(self, base, k):
        """Кадр героя k поверх base (float32, размер окна)."""
        a = self.AL[k][..., None]
        return base * (1 - a) + self.toned(k) * a


def _shift(a, dx, dy):
    H, W = a.shape[:2]
    return a[np.clip(np.arange(H) + dy, 0, H - 1)][:, np.clip(np.arange(W) + dx, 0, W - 1)]


def _small(a, k=4):
    g = cv2.cvtColor(np.clip(a, 0, 255).astype(np.uint8), cv2.COLOR_BGR2GRAY) if a.ndim == 3 else a
    return cv2.resize(g, (max(8, g.shape[1] // k), max(8, g.shape[0] // k)), interpolation=cv2.INTER_AREA).astype(F32)


def gate_mirror(out, back, k_end=None):
    """Гейт «герой идёт задом», часть 1: ролик возврата — это ролик ухода, пущенный задом наперёд? Сравнение под героем: кадр k возврата
    против кадра ухода с конца. Возвращает (проблемы, число: средняя разница под героем; мало = зеркало)."""
    k_end = len(out.WG) - 1 if k_end is None else k_end
    n2 = len(back.WG)
    ds = []
    for k in range(0, n2, max(1, n2 // 24)):
        j = int(round((1 - k / max(1, n2 - 1)) * k_end))
        u = (np.maximum(back.AL[k], out.AL[j]) > 0.5)
        if u.sum() < 60:
            continue
        ds.append(float(np.abs(back.toned(k) - out.toned(j)).max(-1)[u].mean()))
    score = float(np.mean(ds)) if len(ds) >= 4 else 255.0
    probs = []
    if score < MIRROR_MAX:
        probs.append('герой идёт задом: ролик возврата — это ролик ухода, пущенный задом наперёд (разница под героем %.1f < %.0f). Нужен '
                     'отдельный ролик Flow «первый кадр = пустая сцена, последний = рисунок с героем»' % (score, MIRROR_MAX))
    return probs, round(score, 2)


def gate_ends(out, back, who='actor'):
    """Концы роликов: уход начинается героем и кончается пустой сценой; возврат начинается пустой сценой и кончается героем на месте."""
    probs = []
    Z = out.AL[0] > 0.5                                           # где герой стоит на рисунке
    if Z.sum() < 60:
        probs.append('ролик ухода: в первом кадре героя не видно (он обязан начинаться с рисунка, а кончаться пустой сценой)')
        return probs
    if back is not None:
        a0, a1 = float((back.AL[0] > 0.5)[Z].mean()), float((back.AL[-1] > 0.5)[Z].mean())
        if a0 > 0.5 or a1 < 0.5:
            probs.append('герой идёт задом или ролик возврата не тот: первый кадр обязан быть пустой сценой, последний — рисунком с героем '
                         '(герой на своём месте в первом кадре: %.0f %%, в последнем: %.0f %%)' % (a0 * 100, a1 * 100))
    return probs


def gate_seam(dwin, clip_frame, zone, where):
    """Гейт «скачок героя на стыке»: рисунок и кадр ролика в месте героя — сдвиг не больше SEAM_MAX_PX пикселей кадра."""
    dx, dy, d1, d0 = seam_shift(np.clip(dwin, 0, 255).astype(np.uint8), np.clip(clip_frame, 0, 255).astype(np.uint8), zone)
    j = float((dx * dx + dy * dy) ** 0.5)
    probs = []
    if j > SEAM_MAX_PX:
        probs.append('скачок героя на стыке (%s): %.1f px (dx %d, dy %d) > %.0f px — ролик не приводит героя в позу рисунка; переснять '
                     '(Flow: первый/последний кадр = рисунок) или поправить окно' % (where, j, dx, dy, SEAM_MAX_PX))
    return probs, {'where': where, 'jump_px': round(j, 2), 'dx': dx, 'dy': dy, 'diff': round(d1, 2), 'diff0': round(d0, 2)}


def match_order(samples, cand):
    """Какому кадру ролика соответствует каждый кадр вывода (по пикселям, а не по словам сборщика). samples: [(o, окно вывода)],
    cand: уменьшенные кадры ролика. Возвращает номера кадров ролика по порядку вывода."""
    C = np.stack(cand)
    return [int(np.argmin(np.abs(C - _small(w)[None]).mean((1, 2)))) for _, w in samples]


def gate_order(idx, what):
    """Гейт «герой идёт задом», часть 2: в готовом ролике кадры героя идут по ходу своего ролика (номера растут)."""
    if len(idx) < 4:
        return [], None
    d = np.diff(np.array(idx, np.float64))
    fwd, back = int((d > 0).sum()), int((d < 0).sum())
    share = fwd / max(1, fwd + back)
    probs = []
    if share < 0.8 or idx[-1] <= idx[0]:
        probs.append('герой идёт задом: %s в готовом ролике идёт против своего хода (вперёд %d шагов, назад %d) — ролик героя '
                     'нельзя перематывать задом наперёд' % (what, fwd, back))
    return probs, round(share, 3)


# ---------------------------------------------------------------- кодирование: части без потерь → склейка → сжатие (всё в переднем плане)
def _run(args, who='кодирование'):
    r = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if r.returncode != 0:
        raise ActorError('ffmpeg: %s' % r.stderr.decode('utf-8', 'replace').strip()[-400:], who)


def encode_parts(frames_fn, n, size, fps, parts_dir, part=PART_FRAMES, quiet=True):
    """Кадры → части без потерь (x264 -qp 0) по part кадров, каждая — отдельный запуск ffmpeg в переднем плане. Готовая часть (файл
    на месте) повторно не кодируется: оборванный вызов продолжается с места обрыва. frames_fn(ra, rb) — генератор кадров [ra, rb).
    Возвращает список файлов частей."""
    ff = ffmpeg()
    parts_dir = Path(parts_dir)
    parts_dir.mkdir(parents=True, exist_ok=True)
    W, H = size
    files = []
    for ra in range(0, n, part):
        rb = min(n, ra + part)
        p = parts_dir / ('part_%05d_%05d.mkv' % (ra, rb))
        files.append(p)
        if p.is_file() and p.stat().st_size > 0:
            continue
        tmp = p.with_suffix('.tmp.mkv')
        pr = subprocess.Popen([ff, '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'yuv420p', '-s', '%dx%d' % (W, H), '-r', '%g' % fps] + COLOR_TAGS + ['-i', '-', '-an',
                               '-c:v', 'libx264', '-preset', 'ultrafast', '-qp', '0', '-pix_fmt', 'yuv420p'] + COLOR_TAGS + [str(tmp)], stdin=subprocess.PIPE, stderr=subprocess.PIPE)
        cnt = 0
        try:
            for f in frames_fn(ra, rb):
                pr.stdin.write(bgr_to_i420(f))
                cnt += 1
            pr.stdin.close()
        except BrokenPipeError:
            pass
        err = pr.stderr.read().decode('utf-8', 'replace')
        if pr.wait() != 0 or cnt != rb - ra:
            raise ActorError('часть %d–%d не закодирована (кадров %d из %d): %s' % (ra, rb, cnt, rb - ra, err.strip()[-300:]), 'кодирование')
        os.replace(tmp, p)
        if not quiet:
            print('  часть %d–%d из %d готова' % (ra, rb, n))
    return files


MP4_ARGS = ['-c:v', 'libx264', '-preset', 'slow', '-pix_fmt', 'yuv420p', '-profile:v', 'main', '-movflags', '+faststart'] + COLOR_TAGS
WEBM_ARGS = ['-c:v', 'libvpx-vp9', '-b:v', '0', '-row-mt', '1', '-deadline', 'good', '-cpu-used', '4', '-pix_fmt', 'yuv420p'] + COLOR_TAGS


def encode_final(parts, fps, mp4=None, webm=None, crf=23, webm_crf=38, max_kb=None):
    """Части → готовые mp4 (H.264 main, yuv420p, faststart) и webm (VP9). Пишет во временный файл рядом и ставит на место целиком.
    max_kb — mp4 не крупнее: crf поднимается шагами по 3 (до +9). Возвращает {'crf', 'mp4_kb', 'webm_kb'}."""
    ff = ffmpeg()
    lst = Path(parts[0]).parent / 'parts.txt'
    lst.write_text(''.join("file '%s'\n" % str(Path(p).resolve()).replace("'", "'\\''") for p in parts), encoding='utf-8')
    src = [ff, '-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-r', '%g' % fps, '-i', str(lst), '-an']
    rep = {}
    if mp4:
        mp4 = Path(mp4)
        tmp = mp4.with_name(mp4.stem + '.tmp.mp4')
        for c in (crf, crf + 3, crf + 6, crf + 9):
            _run(src + MP4_ARGS + ['-crf', str(c), str(tmp)])
            rep['crf'] = c
            if not max_kb or tmp.stat().st_size <= max_kb * 1024:
                break
        os.replace(tmp, mp4)
        rep['mp4_kb'] = mp4.stat().st_size // 1024
    if webm:
        webm = Path(webm)
        tmp = webm.with_name(webm.stem + '.tmp.webm')
        _run(src + WEBM_ARGS + ['-crf', str(webm_crf), str(tmp)])
        os.replace(tmp, webm)
        rep['webm_kb'] = webm.stat().st_size // 1024
    return rep


def soft_mask(m, scale=1.0, edge=None):
    """Двоичная маска → мягкая (рецепт fix15.spatch): закрыть дыры, расширить, размыть."""
    k = lambda n: max(3, int(round(n * scale)) | 1)
    m = cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((k(9), k(9)), np.uint8))
    m = cv2.dilate(m, np.ones((k(13), k(13)), np.uint8))
    a = np.clip(cv2.GaussianBlur(m.astype(F32), (0, 0), 6 * scale) * 1.4, 0, 1)
    return a * edge if edge is not None else a


MOTION_THR = 12        # --mask motion: точка «движется» — серый (гаусс 5×5) хоть раз отличается от первого кадра ролика больше чем на столько уровней


def motion_hard(WG, thr=MOTION_THR):
    """Маска героя «только движение» (02.12, Никольский: собака a-dog, голубь c-pigeon). Маска по умолчанию — «ролик ≠ рисунок» (дрожь
    штриха Veo > 22 у каждой линии): после закрытия и расширения она брала 85–90 % окна, и всё окно было ПЕРЕРИСОВКОЙ Veo вместо рисунка.
    Днём эта дрожь считалась «видимостью» героя, ночью тон её гасил (G16 «пропал»), а там, где герой стоит, ночь с героем уходила от ночного
    рисунка (G19 «тон»). Здесь: размытый серый каждого кадра против первого кадра ролика (первый кадр = рисунок) — только то, что
    шевелится; дрожь штриха размытие гасит. Окно G21 (движение целиком в окне) и маска G21 (≥ 90 % движущегося пятна > 40 внутри) — те же."""
    g = [cv2.GaussianBlur(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY).astype(F32), (5, 5), 0) for f in WG]
    d = np.max(np.stack([np.abs(q - g[0]) for q in g]), 0)
    return cv2.morphologyEx((d > thr).astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)).astype(bool)


def _png_l(a):
    return Image.fromarray(np.clip(np.rint(a * 255), 0, 255).astype(np.uint8), 'L')


# ---------------------------------------------------------------- actor
SLOTS = ('day', 'sunset', 'night', 'rain', 'snow', 'tap')


def actor(bdir, name, clip_path, window, aid, slot='day', vname=None, back_path=None, seg=None, out_end=None, away=1.0, mode='auto',
          scale=2.0, hours=None, image=None, image_rect=None, emotion=None, hit=None, night_drawing=False, pingpong=False, kind='hero',
          crf=20, max_kb=900, work=None, dry=False, quiet=False, _post_shift=None, _reverse_back=False, mask_mode='diff', mask_clip=None, replace=False):
    """Ролик героя Veo → файлы героя и запись в building.e2.json. mode: loop (герой остаётся в кадре: первый кадр = последний = рисунок),
    exit (герой уходит; нужен ролик возврата back_path — играется вперёд), auto — по ролику. Возвращает отчёт (числа гейтов).
    Красное — остановка: ни файлы кадра, ни настройки не меняются."""
    who = 'actor'
    if slot not in SLOTS:
        raise ActorError('--slot: %s (есть: %s)' % (slot, ', '.join(SLOTS)), who)
    if mask_mode not in ('diff', 'motion'):
        raise ActorError('--mask: %s (есть: diff — ролик ≠ рисунок, motion — только то, что шевелится)' % mask_mode, who)
    cfg, cfgp = load_cfg(bdir)
    fr = frame_cfg(cfg, name, who)
    fdir = si.frames_dir(bdir)
    dayp = fdir / (name + '.webp')
    if not dayp.is_file():
        raise ActorError('нет дневного рисунка %s' % dayp, who)
    day = imread(dayp).astype(F32)
    FH, FW = day.shape[:2]
    x0, y0, x1, y1 = parse_window(window if isinstance(window, str) else ','.join(str(q) for q in window), FW, FH, who)
    rect = [round(x0 / FW, 5), round(y0 / FH, 5), round(x1 / FW, 5), round(y1 / FH, 5)]
    ww, wh = x1 - x0, y1 - y0
    if image:                                                     # предмет непогоды (будка, зонт) — он был на входе Veo: кладём под героя
        ir = image_rect or rect
        ip = fdir / image
        if not ip.is_file():
            raise ActorError('нет картинки непогоды %s' % ip, who)
        im = np.array(Image.open(ip).convert('RGBA'))
        ix0, iy0, ix1, iy1 = [int(round(ir[0] * FW)), int(round(ir[1] * FH)), int(round(ir[2] * FW)), int(round(ir[3] * FH))]
        im = cv2.resize(im, (ix1 - ix0, iy1 - iy0), interpolation=cv2.INTER_AREA).astype(F32)
        a = im[..., 3:4] / 255.0
        day[iy0:iy1, ix0:ix1] = day[iy0:iy1, ix0:ix1] * (1 - a) + im[..., 2::-1] * a
    dwin = day[y0:y1, x0:x1].copy()
    free = (x0 <= 0, y0 <= 0, x1 >= FW, y1 >= FH)
    edge = edge_ramp(wh, ww, 10, free)
    clip, fps = read_clip(clip_path, seg, who)
    back = None
    if back_path:
        bclip, bfps = read_clip(back_path, None, who)
        if abs(bfps - fps) > 0.5:
            raise ActorError('ролики ухода и возврата с разной частотой кадров: %.2f и %.2f' % (fps, bfps), who)
    # --- режим: петля или уход ---
    probe = Hero(clip, dwin, 'first', 'drawing', edge, who, 'ролик героя', _post_shift)
    zone0 = probe.AL[0] > 0.5
    h_last = Hero(clip, dwin, 'first', 'last', edge, who, 'ролик героя', _post_shift)
    Z = h_last.AL[0] > 0.5                                        # герой первого кадра относительно последнего: пусто, если ролик — петля
    leaves = Z.sum() >= 60 and float((np.abs(h_last.toned(0) - h_last.toned(len(clip) - 1)).max(-1) > HERO_THR)[Z].mean()) > 0.5
    if mode == 'auto':
        mode = 'exit' if (back_path or leaves) else 'loop'
    rep = {'frame': name, 'actor': aid, 'slot': slot, 'mode': mode, 'window_px': [x0, y0, x1, y1], 'rect': rect, 'fps': fps,
           'match': round(probe.tm, 3), 'ecc': round(probe.cc, 3), 'gain': [round(float(v), 3) for v in probe.gain[::-1]], 'gates': []}
    probs = []
    # совмещение: фон ролика (вне героя) обязан лежать на рисунке без сдвига
    bgm = (np.max(np.stack([a for a in probe.AL[::max(1, len(probe.AL) // 12)]]), 0) < 0.05).astype(F32)
    dx, dy, d1, d0 = seam_shift(np.clip(dwin, 0, 255).astype(np.uint8), np.clip(probe.toned(0), 0, 255).astype(np.uint8), bgm, 3)
    rep['bg_shift_px'] = [dx, dy]
    if abs(dx) + abs(dy) > 0:
        probs.append('ролик лёг на рисунок со сдвигом %d,%d px (вне героя) — совмещение не удалось; вход Veo обязан быть точной вырезкой окна' % (dx, dy))
    if mode == 'loop':
        H = probe
        seq = [('o', k) for k in range(len(H.WG))]
        p, m = gate_seam(H.toned(0), H.toned(len(H.WG) - 1), None, 'шов петли: последний кадр → первый')
        rep['gates'].append(m)
        if pingpong:
            if kind == 'hero':
                raise ActorError('--pingpong (вперёд–назад) — только для воды, листвы и ткани (--kind water): герой задом не ходит', who)
            seq = seq + seq[-2:0:-1]
        elif p or m['diff0'] > 12:
            probs += p or ['петля со швом: последний кадр ролика не равен первому (разница %.1f уровня) — нужен ролик «первый кадр = '
                           'последний = рисунок»' % m['diff0']]
        if leaves:
            probs.append('герой ушёл и не вернулся: ролик кончается пустой сценой — нужен ролик возврата (--back, Flow «первый кадр = пусто, '
                         'последний = рисунок»); задом наперёд станок героя не возвращает')
        p, m = gate_seam(dwin, H.toned(0), zone0 if zone0.sum() >= 60 else None, 'рисунок → первый кадр ролика')
        probs += p
        rep['gates'].append(m)
        if mask_mode == 'motion':
            hard = motion_hard(H.WG)
        else:
            st = np.stack([cv2.cvtColor(g, cv2.COLOR_BGR2GRAY).astype(F32) for g in H.WG[::2]]).std(0)
            dmax = np.max(np.stack([np.abs(H.toned(k) - dwin).max(-1) for k in range(0, len(H.WG), 3)]), 0)
            hard = (st > 5) | (dmax > 22)
        HB = None
    else:
        if mask_mode != 'diff':
            raise ActorError('--mask motion — только для петли (герой остаётся в кадре); у ухода и возврата маска — сам герой', who)
        H = h_last
        k_end = min(len(H.WG) - 1, int(round(out_end * fps))) if out_end else len(H.WG) - 1
        if not back_path:
            raise ActorError('герой ушёл и не вернулся: ролик кончается пустой сценой, а ролика возврата нет (--back, Flow «первый кадр = '
                             'пустая сцена, последний = рисунок с героем»). Задом наперёд станок героя не возвращает (урок 13.11)', who)
        if _reverse_back:                                         # тестовый ключ красного случая: «возврат» = уход задом наперёд
            bclip = clip[k_end::-1]
        HB = Hero(bclip, dwin, 'last', 'first', edge, who, 'ролик возврата', _post_shift if _post_shift and not _reverse_back else None)
        probs += gate_ends(H, HB, who)
        p, sc = gate_mirror(H, HB, k_end)
        probs += p
        rep['mirror_diff'] = sc
        zone = Z if Z.sum() >= 60 else None
        for q, m in (gate_seam(dwin, H.toned(0), zone, 'рисунок → первый кадр ухода'), gate_seam(dwin, HB.toned(len(HB.WG) - 1), zone, 'последний кадр возврата → рисунок')):
            probs += q
            rep['gates'].append(m)
        seq = [('o', k) for k in range(k_end + 1)] + [None] * int(round(away * fps)) + [('r', k) for k in range(len(HB.WG))]
        hard = np.max(np.stack([H.AL[k] for k in range(k_end + 1)] + HB.AL), 0) > 0.3
    if mask_clip:                                                 # --mask-clip u0,v0,u1,v1 (доли кадра): маска только внутри (06.12: кнопки G7 задевали кончики ботинок и штатива)
        hh, hw = hard.shape[:2]
        cx0, cy0 = int(round((mask_clip[0] * FW - x0) / (x1 - x0) * hw)), int(round((mask_clip[1] * FH - y0) / (y1 - y0) * hh))
        cx1, cy1 = int(round((mask_clip[2] * FW - x0) / (x1 - x0) * hw)), int(round((mask_clip[3] * FH - y0) / (y1 - y0) * hh))
        keep = np.zeros(hard.shape[:2], bool)
        keep[max(cy0, 0):max(cy1, 0), max(cx0, 0):max(cx1, 0)] = True
        hard = hard & keep if hard.ndim == 2 else hard & keep[..., None]
    rep['frames'], rep['len_s'] = len(seq), round(len(seq) / fps, 3)
    if kind == 'hero':                                            # G21 при приёме: движение героя целиком внутри окна (фотограф 28.11)
        p, rep['window_motion'] = window_motion(clip, None, free)
        probs += p
    rep['problems'] = probs
    if probs:
        raise ActorError('герой «%s», кадр %s — гейты красные, ничего не записано:\n   - %s' % (aid, name, '\n   - '.join(probs)), who)
    # --- вывод: размер ролика ×scale к окну (не крупнее исходника), чётные стороны ---
    sc = max(1.0, min(float(scale), abs(float(probe.Wm[0, 0]))))  # Wm[0,0] — пикселей ролика на пиксель окна: крупнее исходника не делаем
    ow, oh = int(round(ww * sc / 2)) * 2, int(round(wh * sc / 2)) * 2
    up = lambda a, it=cv2.INTER_CUBIC: cv2.resize(a, (ow, oh), interpolation=it) if (ow, oh) != (ww, wh) else a
    T = np.array([[ww / ow, 0, 0], [0, wh / oh, 0], [0, 0, 1]], np.float64)

    def big(hero, k):                                             # кадр ролика сразу в размер вывода (один пересчёт, без двойного)
        M = (np.vstack([hero.Wm, [0, 0, 1]]) @ T)[:2].astype(F32)
        src = (clip if hero is H else bclip)[k]
        g = cv2.warpAffine(src, M, (ow, oh), flags=cv2.INTER_AREA | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE)
        return np.clip(g.astype(F32) * hero.gain, 0, 255)
    dbig = up(np.clip(dwin, 0, 255).astype(np.uint8)).astype(F32)

    def frames(ra=0, rb=None):
        for q in seq[ra:rb]:
            if q is None:
                yield dbig.astype(np.uint8)
            elif mode == 'loop':
                yield big(H, q[1]).astype(np.uint8)
            else:                                                 # уход и возврат: герой поверх рисунка (фон двух роликов — один и тот же рисунок)
                hero = H if q[0] == 'o' else HB
                a = up(hero.AL[q[1]], cv2.INTER_LINEAR)[..., None]
                yield np.clip(dbig * (1 - a) + big(hero, q[1]) * a, 0, 255).astype(np.uint8)
    mask = soft_mask(up(hard.astype(np.uint8), cv2.INTER_NEAREST), sc, up(edge, cv2.INTER_LINEAR))
    rep['mask_cover'], rep['mask_mode'] = round(float((mask > 0.5).mean()), 4), mask_mode
    if rep['mask_cover'] < 0.002:
        raise ActorError('маска героя пустая: ролик не отличается от рисунка — живости нет', who)
    vname = vname or ('vid_%s_%s' % (aid.replace('-', '_'), slot) if slot != 'day' else 'vid_%s' % aid.replace('-', '_'))
    rep['name'], rep['video_px'] = vname, [ow, oh]
    variant = {'name': vname, 'rect': rect, 'video': vname + '.mp4', 'mask': vname + '_mask.png'}
    if hours:
        variant['hours'] = list(hours)
    if image:
        variant['image'] = image
        if image_rect and [round(q, 5) for q in image_rect] != rect:
            variant['imageRect'] = [round(q, 5) for q in image_rect]
    lst = fr.setdefault('effects', {}).setdefault('actors', {}).setdefault('list', [])
    a = next((q for q in lst if q.get('id') == aid), None)
    if a is None:
        a = {'id': aid, 'emotion': False, 'rect': rect, 'media': {}}
        lst.append(a)
    if slot == 'tap':
        a['media']['tap'] = variant
        if hit or not a.get('hit'):
            a['hit'] = [round(q, 5) for q in (hit or rect)]
    else:
        cur = a['media'].get(slot)
        cur = cur if isinstance(cur, list) else []
        a['media'][slot] = ([] if replace else [q for q in cur if q.get('name') != vname]) + [variant]   # --replace: прежние варианты слота уходят из ротации (файлы остаются)
    if night_drawing:
        a['media']['night'] = 'drawing'
    if emotion is not None:
        a['emotion'] = bool(emotion)
    rep['draft'] = check_cfg(bdir, cfg)                           # настройки обязаны проходить схему ДО записи файлов
    if dry:
        if not quiet:
            print('[dry-run] герой «%s» → кадр %s, %s: %s, %d кадров (%.1f с), маска %.1f %% окна — файлы не тронуты' % (aid, name, slot, mode, len(seq), len(seq) / fps, rep['mask_cover'] * 100))
        return rep
    work = si.work_dir(bdir, work)
    tmp = Path(tempfile.mkdtemp(prefix='stanok-actor-'))
    parts = encode_parts(frames, len(seq), (ow, oh), fps, tmp / 'parts')
    rep.update(encode_final(parts, fps, tmp / (vname + '.mp4'), tmp / (vname + '.webm'), crf=crf, max_kb=max_kb))
    _png_l(mask).save(tmp / (vname + '_mask.png'), optimize=True)
    fdir.mkdir(parents=True, exist_ok=True)
    for fn in (vname + '.mp4', vname + '.webm', vname + '_mask.png'):
        shutil.copyfile(tmp / fn, fdir / (fn + '.tmp'))
        os.replace(fdir / (fn + '.tmp'), fdir / fn)
    variant['end'] = rep['end'] = clip_end(fdir / (vname + '.mp4'), fdir / (vname + '_mask.png'))[0]     # e2.0.45: конец движения героя
    save_cfg(bdir, cfg, fdir)
    rep['sheet'] = str(tone_sheet(bdir, name, rect, dwin, frames, len(seq), mask, work, vname))
    j = si.load_journal(work)
    j.setdefault('steps', []).append({'step': 'actor', 'frame': name, 'actor': aid, 'slot': slot, 'name': vname, 'mode': mode, 'when': datetime.date.today().isoformat(),
                                      'clip': {'file': Path(clip_path).name, 'sha256': sha(Path(clip_path).read_bytes())},
                                      'back': {'file': Path(back_path).name, 'sha256': sha(Path(back_path).read_bytes())} if back_path else None,
                                      'window_px': [x0, y0, x1, y1], 'match': rep['match'], 'gates': rep['gates']})
    si.save_journal(work, j)
    if not quiet:
        print('герой «%s» → кадр %s, вариант %s (%s): %s, %d×%d, %d кадров (%.1f с), mp4 %d КБ (crf %d), webm %d КБ; совпадение %.2f; маска %.1f %% окна'
              % (aid, name, slot, vname, mode, ow, oh, len(seq), len(seq) / fps, rep['mp4_kb'], rep['crf'], rep['webm_kb'], rep['match'], rep['mask_cover'] * 100))
        for m in rep['gates']:
            print('  стык «%s»: %.1f px' % (m['where'], m['jump_px']))
        print('  лист тона (день · закат · ночь): %s' % rep['sheet'])
        if not a.get('emotion'):
            print('  изюминка (emotion: true) ставится, когда у героя есть день и варианты на каждую погоду кадра: stanok.py config %s set %s.effects.actors.list.%s.emotion true' % (bdir, name, aid))
    return rep


def tone_sheet(bdir, name, rect, dwin, frames_fn, n, mask, work, vname):
    """Лист «герой во всех версиях»: средний кадр ролика в дне, закате и ночи тем же правилом, что движок:
    версия + (ролик − день) × (версия / день, размыто). Для глаз агента; гейт на телефоне — G7 и G10."""
    fdir = si.frames_dir(bdir)
    mid = next(f for i, f in enumerate(frames_fn(n // 2, n // 2 + 1)))
    wh, ww = dwin.shape[:2]
    mid = cv2.resize(mid, (ww, wh), interpolation=cv2.INTER_AREA).astype(F32)
    m = cv2.resize(mask, (ww, wh), interpolation=cv2.INTER_AREA)[..., None]
    tiles = [np.clip(dwin * (1 - m) + mid * m, 0, 255)]
    day = imread(fdir / (name + '.webp')).astype(F32)
    FH, FW = day.shape[:2]
    x0, y0 = int(round(rect[0] * FW)), int(round(rect[1] * FH))
    dw = day[y0:y0 + wh, x0:x0 + ww]
    for suf in ('_sunset', '_night'):
        p = fdir / (name + suf + '.webp')
        if p.is_file():
            v = imread(p).astype(F32)[y0:y0 + wh, x0:x0 + ww]
            R = (cv2.GaussianBlur(v, (0, 0), 6) + 4.0) / (cv2.GaussianBlur(dw, (0, 0), 6) + 4.0)
            tiles.append(np.clip(v + m * (mid - dw) * np.clip(R, 0, 1.5), 0, 255))
    d = Path(work) / 'veo' / vname
    d.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(d / 'sheet.jpg'), np.concatenate(tiles, 1).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 88])
    return d / 'sheet.jpg'


# ---------------------------------------------------------------- show
def _ss(x):
    t = min(1.0, max(0.0, x))
    return t * t * (3 - 2 * t)


class Show:
    """Шоу кадра: основа (ролик-снос) + герой. Ось вывода (o — кадр вывода, NP — кадров до начала основы):
      0 … NP: сцена стоит (первый кадр основы), герой уходит своим роликом; основа: снос → стало → пауза → отмотка;
      с back_at секунд основы: ролик возврата героя ВПЕРЁД; в конце hold секунд герой на месте. В зоне героя первый и последний кадры —
      сам рисунок (стык без скачка)."""

    def __init__(self, bdir, name, video, rect=None, baked=True, pause=2.0, rev_speed=2.5, after=None, after_fade=1.2, hero_out=None,
                 hero_back=None, window=None, pre=None, hold=1.2, back_at=None, out_end=None, old_hero=None, old_zone=None,
                 _break=None, _post_shift=None):
        who = self.who = 'show'
        self.bdir, self.name = bdir, name
        self.cfg, _ = load_cfg(bdir)
        self.fr = frame_cfg(self.cfg, name, who)
        fdir = self.fdir = si.frames_dir(bdir)
        if not (fdir / (name + '.webp')).is_file():
            raise ActorError('нет дневного рисунка %s.webp в %s' % (name, fdir), who)
        day = imread(fdir / (name + '.webp')).astype(F32)
        FH, FW = day.shape[:2]
        old = ((self.fr.get('effects') or {}).get('show') or {}).get('video') or {}
        rect = rect or old.get('rect')
        if not rect:
            raise ActorError('нужна рамка ролика в кадре: --rect u0,v0,u1,v1 (в настройках кадра шоу ещё нет)', who)
        self.rect = [float(q) for q in rect]
        if not (0 <= self.rect[0] < self.rect[2] <= 1 and 0 <= self.rect[1] < self.rect[3] <= 1):
            raise ActorError('рамка ролика вылезла за кадр: %r' % (self.rect,), who)
        rx0, ry0 = int(round(self.rect[0] * FW)), int(round(self.rect[1] * FH))
        W, H = int(round((self.rect[2] - self.rect[0]) * FW / 2)) * 2, int(round((self.rect[3] - self.rect[1]) * FH / 2)) * 2
        W, H = min(W, FW - rx0), min(H, FH - ry0)
        self.W, self.H, self.rx0, self.ry0 = W, H, rx0, ry0
        self.drawing = day[ry0:ry0 + H, rx0:rx0 + W].copy()
        self.free = (rx0 <= 0, ry0 <= 0, rx0 + W >= FW, ry0 + H >= FH)
        self.video = Path(video)
        info = video_info(self.video)
        if not info['frames'] or not info['fps']:
            raise ActorError('ролик %s не читается' % video, who)
        self.fps = fps = float(info['fps'])
        self.src_sha = sha(self.video.read_bytes())
        # --- основа ---
        self.baked, self.S, self.warp = baked, None, None
        if baked:
            if info['size'] != [W, H]:
                raise ActorError('ролик-снос %d×%d, а рамка шоу в кадре — %d×%d px: готовый ролик (--baked) обязан быть снят ровно в рамку; '
                                 'сырой ролик Veo подаётся без --baked (станок совместит и испечёт сам)' % (info['size'][0], info['size'][1], W, H), who)
            n = self._scan(old_hero, old_zone)
            self.base = list(range(n))
        else:
            clip, _ = read_clip(self.video, None, who)
            tm, cc, Wm = si.locate(clip[0], np.clip(self.drawing, 0, 255).astype(np.uint8))
            if tm < ALIGN_MIN:
                raise ActorError('ролик не совпал с рисунком в рамке шоу (совпадение контуров %.2f < %.2f): первый кадр Veo обязан быть рисунком' % (tm, ALIGN_MIN), who)
            self.match = round(tm, 3)
            S = [cv2.warpAffine(f, Wm, (W, H), flags=cv2.INTER_AREA | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE) for f in clip]
            gn = np.clip(np.median(self.drawing.reshape(-1, 3), 0) / np.maximum(np.median(S[0].reshape(-1, 3), 0), 1), 0.85, 1.15)
            S = [np.clip(f.astype(F32) * gn, 0, 255).astype(np.uint8) for f in S]
            nf = len(S)
            if after:                                             # рисунок «стало»: сцена темнеет и проявляется он (затемнение перед развязкой)
                A = imread(after).astype(F32)
                if A.shape[:2] != (FH, FW):
                    A = cv2.resize(A, (FW, FH), interpolation=cv2.INTER_AREA)
                A = A[ry0:ry0 + H, rx0:rx0 + W]
                last, k = S[-1].astype(F32), max(2, int(round(after_fade * fps)))
                for i in range(1, k + 1):
                    t = i / k
                    u = _ss((t - 0.5) * 2)                         # первая половина — сцена темнеет, вторая — проявляется «стало»
                    dim = 1 - 0.65 * _ss(t * 2) if t < 0.5 else 0.35 + 0.65 * u
                    S.append(np.clip((last * (1 - u) + A * u) * dim, 0, 255).astype(np.uint8))
            fwd = list(range(len(S)))
            rv = [fwd[-1 - min(len(fwd) - 1, int(round(i * rev_speed)))] for i in range(int(len(fwd) / rev_speed))] + [0]
            self.base = fwd + [fwd[-1]] * int(round(pause * fps)) + rv
            self.S, self.n_src = S, nf
            self.absent, self.m, self.I_HEAD, self.I_TAIL = None, None, 0, 10 ** 9
            self.first, self.last = S[0].astype(F32), S[self.base[-1]].astype(F32)
        nb = len(self.base)
        # --- герой ---
        self.hero = self.back = None
        self.NP = int(round((pre or 0) * fps))
        self.HOLD = int(round(hold * fps)) if (hero_out or hero_back) else 0
        self.brk = _break or os.environ.get('STANOK_BREAK')
        if hero_out or hero_back:
            if not (hero_out and hero_back):
                raise ActorError('герой в шоу — это два ролика: уход (--hero-out) и возврат Flow «первый кадр = пусто, последний = рисунок» '
                                 '(--hero-back). Задом наперёд станок героя не возвращает (урок 13.11)', who)
            if window is None:
                raise ActorError('нужно окно героя в кадре: --window x,y,w,h (пиксели кадра)', who)
            x0, y0, x1, y1 = parse_window(window, FW, FH, who) if isinstance(window, str) else window
            if x0 < rx0 or y0 < ry0 or x1 > rx0 + W or y1 > ry0 + H:
                raise ActorError('окно героя вылезло за кадр шоу: окно %d,%d … %d,%d, рамка ролика %d,%d … %d,%d' % (x0, y0, x1, y1, rx0, ry0, rx0 + W, ry0 + H), who)
            self.win = (x0 - rx0, y0 - ry0, x1 - x0, y1 - y0)
            self.win_frame = (x0, y0, x1, y1)
            wx0, wy0, ww, wh = self.win
            self.dwin = self.drawing[wy0:wy0 + wh, wx0:wx0 + ww].copy()
            edge = edge_ramp(wh, ww, 18, (x0 <= 0, y0 <= 0, x1 >= FW, y1 >= FH))
            oc, ofps = read_clip(hero_out, None, who)
            bc, bfps = read_clip(hero_back, None, who)
            if abs(ofps - fps) > 0.5 or abs(bfps - fps) > 0.5:
                raise ActorError('частота кадров роликов героя (%.2f, %.2f) не равна частоте ролика шоу (%.2f)' % (ofps, bfps, fps), who)
            self.hero = Hero(oc, self.dwin, 'first', 'last', edge, who, 'ролик ухода героя')
            if self.brk == 'hero-mirror':                         # красный случай: «возврат» — тот же уход задом наперёд (как было до 13.11)
                bc = oc[::-1]
            self.back = Hero(bc, self.dwin, 'last', 'first', edge, who, 'ролик возврата героя', _post_shift)
            self.K_END = min(len(self.hero.WG) - 1, int(round(out_end * fps))) if out_end else len(self.hero.WG) - 1
            self.OR0 = self.NP + (int(round(back_at * fps)) if back_at is not None else nb)
            self.OK0 = self.OR0 + len(self.back.WG) - 1
            self.N_OUT = max(self.NP + nb, self.OK0 + 1) + self.HOLD
            Z0 = np.max(np.stack(self.hero.AL[:int(1.0 * fps) + 1]), 0)
            self.Z = np.clip(cv2.GaussianBlur(cv2.dilate((Z0 > 0.05).astype(np.uint8), np.ones((25, 25), np.uint8)).astype(F32), (0, 0), 5) * 1.6, 0, 1)
            self.shas = {'hero_out': sha(Path(hero_out).read_bytes()), 'hero_back': sha(Path(hero_back).read_bytes())}
        else:
            self.N_OUT = self.NP + nb
            self.shas = {}
        self.len_s = self.N_OUT / fps

    # --- один проход по готовому ролику-сносу: число кадров, последний кадр, «пустое место» вместо старого героя ---
    def _scan(self, old_hero, old_zone):
        fps, W, H = self.fps, self.W, self.H
        head_n = I_TAIL = None
        if old_hero:
            self.I_HEAD, I_TAIL = int(round(old_hero[0] * fps)), int(round(old_hero[1] * fps))
            head_n = int((old_hero[0] - 0.25) * fps) + 1          # медиана — по началу до выхода старого героя из кадра (как bshow25: 0–2 с)
            t_from = int(old_hero[1] * fps)
        cap = Reader(self.video)
        head, tail, n, last = [], [], 0, None
        while True:
            if old_hero and (n < head_n or n >= t_from) or n == 0:
                ok, x = cap.read()
                if not ok:
                    break
                last = x
                if old_hero and n < head_n:
                    head.append(x)
                elif old_hero and n >= t_from:
                    tail.append(x)
                if n == 0:
                    self.first = x.astype(F32)
            else:
                if not cap.grab():
                    break
                last = None
            n += 1
        cap.release()
        if last is None:                                          # последний кадр не декодирован (старого героя нет) — прочитать его
            cap = Reader(self.video)
            for _ in range(n - 1):
                cap.grab()
            ok, last = cap.read()
            cap.release()
        self.last = last.astype(F32)
        self.absent = self.m = None
        self.I_TAIL = 10 ** 9
        if old_hero:
            self.I_TAIL = I_TAIL
            self.absent = np.median(np.stack(head), 0).astype(F32)
            d = np.max(np.stack([np.abs(x.astype(F32) - self.absent).max(-1) for x in head + tail]), 0)
            m = (d > 24).astype(np.uint8)
            if old_zone:                                          # старый герой — только в этой части ролика (доли ролика u0,v0,u1,v1)
                z = np.zeros_like(m)
                z[int(old_zone[1] * H):int(round(old_zone[3] * H)), int(old_zone[0] * W):int(round(old_zone[2] * W))] = 1
                m *= z
            m = cv2.dilate(cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8)), np.ones((25, 25), np.uint8))
            self.m = np.clip(cv2.GaussianBlur(m.astype(F32), (0, 0), 9) * 1.3, 0, 1)[..., None]
        self.n_src = n
        return n

    def _mold(self, bi):
        """Доля «пустого места» вместо старого героя на кадре основы bi."""
        if self.m is None:
            return 0.0
        if bi >= len(self.base):
            return 1.0
        bi = max(0, bi)
        if bi < self.I_HEAD:
            return 1.0
        if bi < self.I_HEAD + 5:
            return 1 - _ss((bi - self.I_HEAD) / 5)
        if bi >= self.I_TAIL:
            return _ss((bi - self.I_TAIL + 1) / 4)
        return 0.0

    def hero_k(self, o):
        if self.hero is None:
            return None
        if o <= self.K_END:
            return ('o', o)
        if o >= self.OR0:
            k = min(o - self.OR0, len(self.back.WG) - 1)
            if self.brk == 'hero-reverse':                        # красный случай: ролик возврата пущен задом наперёд
                k = len(self.back.WG) - 1 - k
            return ('r', k)
        return None

    def _wdraw(self, o):
        """Доля самого рисунка в зоне героя: 1 на первом и последнем кадре."""
        if o < self.OR0:
            return 1 - _ss((o / self.fps - 0.3) / 0.6)
        return _ss((o - self.OK0) / self.fps / 0.6)

    def frames(self, ra=0, rb=None, info=None):
        """Кадры шоу [ra, rb) (uint8 BGR). info — список, куда кладутся (o, кадр героя, окно без героя) для проверок."""
        nb, n_out = len(self.base), self.N_OUT
        rb = n_out if rb is None else min(rb, n_out)
        cap = Reader(self.video) if self.baked else None
        cur, got = -1, None
        for o in range(ra, rb):
            bi = o - self.NP
            if bi < 0:
                f = self.first.copy()
            elif bi < nb:
                if self.baked:
                    i = self.base[bi]
                    while cur < i - 1:
                        cap.grab()
                        cur += 1
                    if cur < i:
                        ok, x = cap.read()
                        cur += 1
                        got = x if ok else None
                    f = got.astype(F32) if got is not None else self.last.copy()
                else:
                    f = self.S[self.base[bi]].astype(F32)
            else:
                f = self.last.copy()
            k0 = self._mold(bi)
            if k0 > 0:
                f = f * (1 - self.m * k0) + self.absent * (self.m * k0)
            if self.hero is not None:
                wx0, wy0, ww, wh = self.win
                base = f[wy0:wy0 + wh, wx0:wx0 + ww].copy()
                k = self.hero_k(o)
                sub = base.copy()
                if k is not None:
                    sub = (self.hero if k[0] == 'o' else self.back).over(sub, k[1])
                z = (self.Z * self._wdraw(o))[..., None]
                if z.max() > 0:
                    sub = sub * (1 - z) + self.dwin * z
                f[wy0:wy0 + wh, wx0:wx0 + ww] = sub
                if info is not None:
                    info.append((o, k, base))
            yield np.clip(f, 0, 255).astype(np.uint8)
        if cap is not None:
            cap.release()

    def timings(self):
        """show.dur, video.t, tod, cam — по длине ролика: начало и хвост как были (или 1 с), время суток и отъезд камеры — к новой длине."""
        sh = (self.fr.get('effects') or {}).get('show') or {}
        ov = sh.get('video') or {}
        ot = ov.get('t')
        odur = sh.get('dur', (ot[1] + 1.0) if ot else None)
        lead = float(ot[0]) if ot else 1.0
        tail = max(0.0, float(odur) - float(ot[1])) if ot and odur is not None else 1.0
        t = [round(lead, 3), round(lead + self.len_s, 3)]
        dur = round(t[1] + tail, 3)
        tod = sh.get('tod')
        if tod and odur and any(q[1] for q in tod):
            tod = [[round(q[0] * dur / odur, 3), q[1]] for q in tod]
        else:
            tod = [[0, 0], [dur, 0]]
        out = {'dur': dur, 't': t, 'tod': tod}
        cam = sh.get('cam')
        if cam and odur:
            d = dur - float(odur)
            out['cam'] = dict(cam, t=[cam['t'][0], cam['t'][1], round(cam['t'][2] + d, 3), round(cam['t'][3] + d, 3)])
        return out

    def check(self, sheet=None):
        """Проход по всем кадрам без кодирования: гейты героя (по пикселям готовых кадров) + маска «ролик ≠ рисунок» + числа.
        Возвращает (проблемы, отчёт, маска)."""
        probs, rep = [], {'frames': self.N_OUT, 'fps': self.fps, 'len_s': round(self.len_s, 3), 'size': [self.W, self.H], 'src_frames': self.n_src, 'gates': []}
        info, dmax = [], np.zeros((self.H, self.W), F32)
        seg = {'o': [], 'r': []}
        cen, first, last, tiles = [], None, None, []
        want = set(int(round(t * self.fps)) for t in np.arange(0, self.len_s, max(0.5, self.len_s / 48))) if sheet else set()
        for o, f in enumerate(self.frames(info=info if self.hero is not None else None)):
            if o % 3 == 0:
                dmax = np.maximum(dmax, np.abs(f.astype(F32) - self.drawing).max(-1))
            if o == 0:
                first = f.copy()
            last = f
            if self.hero is not None:
                _, k, base = info[-1]
                info[-1] = None
                wx0, wy0, ww, wh = self.win
                win = f[wy0:wy0 + wh, wx0:wx0 + ww]
                if k is not None and o % 3 == 0 and (self.hero if k[0] == 'o' else self.back).area(k[1]) > 80 and self._wdraw(o) < 0.05:
                    seg[k[0]].append((o, win.copy()))
                dm = np.abs(win.astype(F32) - base).max(-1) > HERO_THR
                ys, xs = np.nonzero(dm)
                cen.append((float(xs.mean()), float(ys.mean())) if len(xs) > 50 else None)
            if o in want:
                c = cv2.resize(f, (self.W * 200 // self.H, 200))
                cv2.putText(c, '%.1f' % (o / self.fps), (4, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 255), 1)
                tiles.append(c)
        if self.hero is not None:
            H_, B_ = self.hero, self.back
            probs += gate_ends(H_, B_, self.who)
            p, sc = gate_mirror(H_, B_, self.K_END)
            probs += p
            rep['mirror_diff'] = sc
            for key, hero, what in (('o', H_, 'ролик ухода'), ('r', B_, 'ролик возврата')):
                idx = match_order(seg[key], [_small(hero.over(self.dwin, k)) for k in range(len(hero.WG))]) if seg[key] else []
                p, share = gate_order(idx, what)
                probs += p
                rep['order_' + ('out' if key == 'o' else 'back')] = share
            zone = self.Z > 0.5
            kb = int(round(0.9 * self.fps))
            for q, m in (gate_seam(self.dwin, H_.over(self.dwin, 0), zone, 'рисунок → ролик ухода, первый кадр'),
                         gate_seam(self.dwin, H_.over(self.dwin, min(kb, self.K_END)), zone, 'рисунок → ролик ухода, конец проявления'),
                         gate_seam(self.dwin, B_.over(self.dwin, len(B_.WG) - 1), zone, 'ролик возврата, последний кадр → рисунок')):
                probs += q
                rep['gates'].append(m)
            if self.K_END >= self.OR0:
                probs.append('ролик ухода героя (%.1f с) не кончается до начала возврата (%.1f с) — увеличь --pre или сократи уход (--out-end)' % (self.K_END / self.fps, self.OR0 / self.fps))
            if H_.area(self.K_END) > 200 and not any(self.free_win()):
                probs.append('герой в конце ухода ещё в кадре (%d px) и окно не прижато к краю кадра — он растворится у края окна; окно прижать к краю кадра или дать --out-end' % H_.area(self.K_END))
            steps = [((cen[o][0] - cen[o - 1][0]) ** 2 + (cen[o][1] - cen[o - 1][1]) ** 2) ** 0.5 for o in range(1, len(cen)) if cen[o] and cen[o - 1]]
            wx0, wy0, ww, wh = self.win
            core = self.Z >= 0.99
            for nm, fr in (('first', first), ('last', last)):
                dd = np.abs(fr[wy0:wy0 + wh, wx0:wx0 + ww].astype(F32) - self.dwin).max(-1)
                rep['seam_' + nm] = {'mean': round(float(dd[core].mean()), 2) if core.any() else 0.0, 'max': round(float(dd[core].max()), 1) if core.any() else 0.0}
                if core.any() and float(dd[core].mean()) > 2.0:
                    probs.append('скачок героя на стыке: %s кадр шоу в зоне героя не равен рисунку (средняя разница %.1f)' % ('первый' if nm == 'first' else 'последний', float(dd[core].mean())))
            rep.update({'match_out': round(H_.tm, 3), 'match_back': round(B_.tm, 3), 'ecc_out': round(H_.cc, 3), 'ecc_back': round(B_.cc, 3),
                        'gain_out': [round(float(v), 3) for v in H_.gain], 'max_centroid_step_px': round(max(steps or [0]), 1),
                        'pre_s': round(self.NP / self.fps, 3), 'hero_exit_s': round(self.K_END / self.fps, 2), 'back_start_s': round(self.OR0 / self.fps, 2),
                        'back_end_s': round(self.OK0 / self.fps, 2), 'hold_s': round(self.HOLD / self.fps, 3)})
        mask = soft_mask(dmax > 22, 1.0, edge_ramp(self.H, self.W, 10, self.free))
        rep['mask_cover'] = round(float((mask > 0.5).mean()), 4)
        if rep['mask_cover'] < 0.01:
            probs.append('ролик шоу не отличается от рисунка (маска %.2f %% рамки) — показывать нечего' % (rep['mask_cover'] * 100))
        if sheet and tiles:
            cols = 8
            while len(tiles) % cols:
                tiles.append(np.full_like(tiles[0], 255))
            Path(sheet).parent.mkdir(parents=True, exist_ok=True)
            cv2.imwrite(str(sheet), np.concatenate([np.concatenate(tiles[j:j + cols], 1) for j in range(0, len(tiles), cols)], 0), [cv2.IMWRITE_JPEG_QUALITY, 86])
            rep['sheet'] = str(sheet)
        rep['timings'] = self.timings()
        rep['problems'] = probs
        return probs, rep, mask

    def free_win(self):
        x0, y0, x1, y1 = self.win_frame
        FW, FH = self.cfg.get('look', {}).get('frameSize', [768, 1365])
        return (x0 <= 0, y0 <= 0, x1 >= FW, y1 >= FH)


def show(bdir, name, video, out_name=None, mask_mode='make', crf=23, webm_crf=38, parts_dir=None, part=PART_FRAMES, work=None, dry=False,
         quiet=False, **kw):
    """Шоу кадра одной командой: проверки → кодирование частями (передний план) → файлы в frames/ → тайминги в building.e2.json.
    mask_mode: make — маска «ролик ≠ рисунок» считается заново; keep — остаётся прежний файл маски. Возвращает отчёт."""
    sb = Show(bdir, name, video, **kw)
    work = si.work_dir(bdir, work)
    rep_dir = work / 'show' / name
    probs, rep, mask = sb.check(sheet=rep_dir / 'sheet.jpg')
    if probs:
        raise ActorError('шоу кадра %s — гейты красные, ничего не записано:\n   - %s' % (name, '\n   - '.join(probs)), 'show')
    sfx = name.rsplit('_', 1)[-1]
    old = ((sb.fr.get('effects') or {}).get('show') or {}).get('video') or {}
    vname = (out_name or (old.get('video') or 'vid_%s_show.mp4' % sfx)).rsplit('.', 1)[0]
    mname = old.get('mask') if (mask_mode == 'keep' and old.get('mask')) else vname + '_mask.png'
    tm = rep['timings']
    sh = sb.fr.setdefault('effects', {}).setdefault('show', {})
    v = dict(old)
    v.update({'rect': old.get('rect') or [round(q, 6) for q in sb.rect], 'video': vname + '.mp4', 'mask': mname, 't': tm['t']})
    sh.update({'type': 'video', 'dur': tm['dur'], 'video': v, 'tod': tm['tod']})
    if 'cam' in tm:
        sh['cam'] = tm['cam']
    rep['draft'] = check_cfg(bdir, sb.cfg)                        # схема — до кодирования и записи
    rep['name'] = vname
    if dry:
        if not quiet:
            print('[dry-run] шоу кадра %s: %d кадров (%.3f с), dur %.3f, t %s — файлы не тронуты' % (name, sb.N_OUT, sb.len_s, tm['dur'], tm['t']))
        return rep
    tmp = Path(parts_dir) if parts_dir else Path(tempfile.mkdtemp(prefix='stanok-show-'))
    key = sha(json.dumps([sb.src_sha, sb.shas, sb.N_OUT, sb.NP, sb.HOLD, sb.W, sb.H, getattr(sb, 'OR0', 0), getattr(sb, 'K_END', 0), sb.brk], sort_keys=True).encode())[:16]
    parts = encode_parts(lambda ra, rb: sb.frames(ra, rb), sb.N_OUT, (sb.W, sb.H), sb.fps, tmp / ('parts-' + key), part, quiet)
    fdir = sb.fdir
    rep.update(encode_final(parts, sb.fps, tmp / (vname + '.mp4'), tmp / (vname + '.webm'), crf=crf, webm_crf=webm_crf))
    got = video_info(tmp / (vname + '.mp4'))
    if got['frames'] != sb.N_OUT:
        raise ActorError('в готовом mp4 %d кадров, а должно быть %d — кодирование оборвалось; файлы кадра не тронуты' % (got['frames'], sb.N_OUT), 'show')
    for fn in (vname + '.mp4', vname + '.webm'):
        shutil.copyfile(tmp / fn, fdir / (fn + '.tmp'))
        os.replace(fdir / (fn + '.tmp'), fdir / fn)
    if mask_mode != 'keep' or not (fdir / mname).is_file():
        _png_l(mask).save(tmp / mname, optimize=True)              # не писать сквозь ссылку: файл встаёт на место целиком
        shutil.copyfile(tmp / mname, fdir / (mname + '.tmp'))
        os.replace(fdir / (mname + '.tmp'), fdir / mname)
    save_cfg(bdir, sb.cfg, fdir)
    rep_dir.mkdir(parents=True, exist_ok=True)
    (rep_dir / 'show.json').write_text(json.dumps(rep, ensure_ascii=False, indent=1, default=float) + '\n', encoding='utf-8')
    j = si.load_journal(work)
    j.setdefault('steps', []).append({'step': 'show', 'frame': name, 'name': vname, 'when': datetime.date.today().isoformat(), 'video': {'file': sb.video.name, 'sha256': sb.src_sha},
                                      'hero': sb.shas or None, 'frames': sb.N_OUT, 'len_s': rep['len_s'], 'timings': tm})
    si.save_journal(work, j)
    bad = gate_timing(bdir, [name])[0]
    if bad:
        raise ActorError('после записи тайминги не сходятся с роликом:\n   - ' + '\n   - '.join(bad), 'show')
    if not quiet:
        print('шоу кадра %s → %s.mp4 (%d КБ) + .webm (%d КБ): %d×%d, %d кадров, %.3f с; show.dur %.3f, video.t %s; маска %.0f %% рамки'
              % (name, vname, rep['mp4_kb'], rep['webm_kb'], sb.W, sb.H, sb.N_OUT, sb.len_s, tm['dur'], tm['t'], rep['mask_cover'] * 100))
        for m in rep['gates']:
            print('  стык «%s»: %.1f px' % (m['where'], m['jump_px']))
        print('  лист: %s' % rep.get('sheet'))
    return rep


# ---------------------------------------------------------------- G14: тайминги json против длины роликов
def gate_timing(bdir, frames=None, cfg=None):
    """G14 «ролики и тайминги»: у шоу окно показа video.t равно длине ролика, показ dur не короче окна, время суток и камера — внутри
    показа; mp4 и webm одной длины; у роликов героев маска того же соотношения сторон. Возвращает (проблемы, сколько роликов проверено)."""
    cfg = cfg or load_cfg(bdir)[0]
    fdir = si.frames_dir(bdir)
    probs, n = [], 0
    for f in cfg.get('frames', []):
        nm = f.get('name')
        if frames and nm not in frames:
            continue
        fx = f.get('effects') or {}
        sh = fx.get('show') or {}
        v = sh.get('video')
        if sh.get('type') == 'video' and v:
            p = fdir / v['video']
            if p.is_file():
                n += 1
                vi = video_info(p)
                t, dur = v['t'], sh.get('dur', 12)
                if abs((t[1] - t[0]) - vi['len_s']) > TIMING_TOL_S:
                    probs.append('кадр %s, шоу: тайминги json не сходятся с длиной ролика — video.t = %s (%.3f с), а %s идёт %.3f с (%d кадров) — пересобрать: stanok show'
                                 % (nm, t, t[1] - t[0], v['video'], vi['len_s'], vi['frames']))
                if dur + 1e-6 < t[1]:
                    probs.append('кадр %s, шоу: показ dur = %s с короче окна ролика video.t = %s' % (nm, dur, t))
                tod = sh.get('tod')
                if tod and (abs(tod[-1][0] - dur) > TIMING_TOL_S or any(q[0] > dur + 1e-6 for q in tod)):
                    probs.append('кадр %s, шоу: время суток tod кончается на %s с, а показ dur = %s с' % (nm, tod[-1][0], dur))
                w = p.with_suffix('.webm')
                if w.is_file():
                    wi = video_info(w)
                    if wi['fps'] and wi['frames'] > 0 and abs(wi['len_s'] - vi['len_s']) > 0.25:
                        probs.append('кадр %s, шоу: mp4 идёт %.2f с, а webm — %.2f с (разные ролики)' % (nm, vi['len_s'], wi['len_s']))
                mp = fdir / v['mask']
                if mp.is_file():
                    mw, mh = Image.open(mp).size
                    if abs(mw / mh - vi['size'][0] / vi['size'][1]) > 0.02:
                        probs.append('кадр %s, шоу: маска %d×%d не того соотношения, что ролик %d×%d' % (nm, mw, mh, vi['size'][0], vi['size'][1]))
        for a in (fx.get('actors') or {}).get('list', []):
            for sl, m in (a.get('media') or {}).items():
                for q in ([m] if isinstance(m, dict) else (m if isinstance(m, list) else [])):
                    if not q.get('video') or not (fdir / q['video']).is_file():
                        continue
                    n += 1
                    vi = video_info(fdir / q['video'])
                    if vi['frames'] < 2:
                        probs.append('кадр %s, герой «%s»: ролик %s не читается' % (nm, a.get('id'), q['video']))
                        continue
                    mp = fdir / q['mask'] if q.get('mask') else None
                    if mp and mp.is_file():
                        mw, mh = Image.open(mp).size
                        if abs(mw / mh - vi['size'][0] / vi['size'][1]) > 0.02:
                            probs.append('кадр %s, герой «%s»: маска %s (%d×%d) не того соотношения, что ролик (%d×%d)' % (nm, a.get('id'), q['mask'], mw, mh, vi['size'][0], vi['size'][1]))
    return probs, n


WIN_MOVE_THR = 40       # G21: точка «движется» — серый (размытый 5×5) отличается от первого кадра ролика больше чем на столько уровней
WIN_PART_MIN = 0.01     # G21: движение считается частью героя, если связное пятно ≥ 1 % окна (штрихи Veo, капли, шум — мельче)
WIN_EDGE_RUN = 0.05     # G21: пятно движения лежит на крае окна сплошным отрезком ≥ 5 % стороны — герой продолжается за окном (фотограф 28.11: 28 %)
WIN_EDGE_BAND = 0.03    # G21: полоса края окна, доля высоты окна
WIN_OUT_MAX = 0.10      # G21: у пятна движения вне маски (маска < 0,5) не больше 10 % точек — иначе маска режет движение (двойник)


END_FRAC = 0.25      # конец живого: последний кадр, где движение героя (против кадра 0, в маске) ≥ этой доли наибольшего
END_PAD_S = 0.3      # + запас: герой досаживается в позу рисунка
END_THR = 16         # серый (размытый) отличается от кадра 0 больше — точка движется


def clip_end(video, mask_path=None):
    """e2.0.45 (отзыв Нарека 02.12 «ночью пара застывает»): секунда ролика героя, где кончилось его движение. Последний кадр ролика = рисунок,
    и у многих роликов Veo герой садится в эту позу за 1–4 с до конца файла (пара Погоса — 2,5 с): этот тихий хвост плюс пауза расписания
    держали героя мёртвым рисунком до 14 с. Движок считает ролик законченным на end (дальше — затухание и пауза). Возвращает (end, длина, кривая)."""
    clip, fps = read_clip(video, who='ends')
    G = [cv2.GaussianBlur(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY), (5, 5), 0).astype(F32) for f in clip]
    H, W = G[0].shape
    m = np.ones((H, W), bool)
    if mask_path and Path(mask_path).is_file():
        m = np.asarray(Image.open(mask_path).convert('L').resize((W, H))) > 128
        if not m.any():
            m = np.ones((H, W), bool)
    r = np.array([float((np.abs(g - G[0])[m] > END_THR).mean()) for g in G])
    n, dur = len(r), len(r) / fps
    if r.max() <= 1e-4:
        return round(dur, 2), round(dur, 2), r
    k = int(np.where(r >= END_FRAC * r.max())[0][-1])
    end = min(dur, max(0.5 * dur, (k + 1) / fps + END_PAD_S))
    return round(end, 2), round(dur, 2), r


def slim(bdir, names, max_kb=360, crf=26, key_s=None, dry=False):
    """stanok slim <здание> <vid_…>[,<vid_…>] (e2.0.109, задача 179: кучер Никольского 660–730 КБ — герой выходил на 5,6 с): ролик героя, уже лежащий
    в frames/, — заново в mp4 не крупнее max_kb (crf от 26 шагами по 2, не выше crf + 10; при crf 26 SSIM с роликом станка (crf 20) 0,986). Ключ — как у
    кодера (key_s — ключ каждые key_s с: замер 24.12 — ключ раз в 0,5 с удваивает размер зернистого ролика Veo). webm не трогается (он только у браузеров
    без H.264). Кадры, маска, окно и настройки не меняются (число и размер кадров сверяются). Пишет во временный рядом и ставит целиком."""
    import json as _json
    fdir = si.frames_dir(bdir)
    ff = ffmpeg()
    fp = shutil.which('ffprobe', path=str(Path(ff).parent) + os.pathsep + os.environ.get('PATH', '')) or 'ffprobe'
    probe = lambda p: _json.loads(subprocess.run([fp, '-v', 'error', '-count_frames', '-select_streams', 'v', '-show_entries',
                                                  'stream=width,height,nb_read_frames,r_frame_rate', '-of', 'json', str(p)],
                                                 capture_output=True, text=True).stdout)['streams'][0]
    keys = lambda p: subprocess.run([fp, '-v', 'error', '-select_streams', 'v', '-show_entries', 'packet=flags', '-of', 'csv=p=0', str(p)],
                                    capture_output=True, text=True).stdout.count('K')
    rows = []
    for nm in names:
        src = fdir / (nm + '.mp4')
        if not src.is_file():
            raise ActorError('нет ролика %s' % src, 'slim')
        a = probe(src)
        rate = a['r_frame_rate']
        g = max(1, int(round(float(rate.split('/')[0]) / float(rate.split('/')[1] or 1) * key_s))) if key_s else None
        ka = ['-g', str(g), '-keyint_min', str(g), '-sc_threshold', '0'] if g else []
        row = {'name': nm, 'kb0': src.stat().st_size // 1024, 'keys0': keys(src)}
        if dry:
            rows.append(row)
            continue
        tmp = src.with_name(nm + '.slim.tmp.mp4')
        for c in range(crf, crf + 11, 2):
            _run([ff, '-y', '-v', 'error', '-i', str(src), '-an'] + MP4_ARGS + ka + ['-crf', str(c), str(tmp)], 'slim')
            if tmp.stat().st_size <= max_kb * 1024:
                break
        b = probe(tmp)
        if (b['width'], b['height'], b['nb_read_frames']) != (a['width'], a['height'], a['nb_read_frames']):
            os.replace(tmp, tmp.with_suffix('.bad'))
            raise ActorError('%s: после сжатия другие кадры (%s против %s) — не записано' % (nm, b, a), 'slim')
        os.replace(tmp, src)
        row.update(crf=c, kb=src.stat().st_size // 1024, keys=keys(src))
        rows.append(row)
    for r in rows:
        print('  %-26s mp4 %4d КБ, ключей %3d → %s' % (r['name'], r['kb0'], r['keys0'],
                                                     ('%d КБ (crf %d), ключей %d' % (r['kb'], r['crf'], r['keys'])) if 'kb' in r else 'без записи (--dry-run)'))
    return rows


def ends(bdir, dry=False, quiet=False):
    """stanok ends <здание>: у каждого ролика героя — end (секунда, где кончилось движение). Запись через схему, как config."""
    cfg, p = load_cfg(bdir)
    fdir = si.frames_dir(bdir)
    rows, done = [], {}
    for fr in cfg.get('frames', []):
        for a in ((fr.get('effects') or {}).get('actors') or {}).get('list', []):
            for sl, vs in (a.get('media') or {}).items():
                for v in (vs if isinstance(vs, list) else ([vs] if isinstance(vs, dict) else [])):
                    if not v.get('video'):
                        continue
                    if v['name'] not in done:
                        done[v['name']] = clip_end(fdir / v['video'], fdir / v['mask'] if v.get('mask') else None)[:2]
                    e, d = done[v['name']]
                    rows.append((fr['name'], a['id'], sl, v['name'], v.get('end'), e, d))
                    v['end'] = e
    if not dry:
        save_cfg(bdir, cfg, fdir)
    if not quiet:
        for q in rows:
            print('%-12s %-16s %-6s %-26s end %s → %.2f с из %.2f (тихий хвост %.1f с)' % (q[0], q[1], q[2], q[3], q[4], q[5], q[6], q[6] - q[5]))
        print('%s: роликов %d%s' % (p.name, len(rows), ' (dry-run, не записано)' if dry else ', записано'))
    return rows


def actor_cut(bdir, name, src_name, keep, vname, slot, aid, feather=6, dry=False, quiet=False):
    """stanok actor-cut (e2.0.45, живая логика сцены): вариант героя из ЕГО ЖЕ ролика, где вне keep (доли кадра) каждый кадр = кадр 0
    (= рисунок): ролик ничего не дорисовывает, только режет. Пример — старик Погоса ночью: в дневном ролике к нему слетаются голуби,
    а голубей ночью быть не должно (отзыв Нарека 02.12); ночной вариант — тот же старик без голубей. Маска = маска ролика ∩ keep."""
    who = 'actor-cut'
    cfg, p = load_cfg(bdir)
    fdir = si.frames_dir(bdir)
    fr = frame_cfg(cfg, name, who)
    a = next((q for q in ((fr.get('effects') or {}).get('actors') or {}).get('list', []) if q.get('id') == aid), None)
    if a is None:
        raise ActorError('на кадре %s нет героя %s' % (name, aid), who)
    src = next((v for vs in a['media'].values() for v in (vs if isinstance(vs, list) else [vs]) if isinstance(v, dict) and v.get('name') == src_name), None)
    if not src or not src.get('video'):
        raise ActorError('у героя %s нет ролика %s' % (aid, src_name), who)
    clip, fps = read_clip(fdir / src['video'], who=who)
    H, W = clip[0].shape[:2]
    r = src['rect']
    if not (r[0] <= keep[0] < keep[2] <= r[2] and r[1] <= keep[1] < keep[3] <= r[3]):
        raise ActorError('keep %r — внутри прямоугольника ролика %r' % (keep, r), who)
    kx0, ky0 = int(round((keep[0] - r[0]) / (r[2] - r[0]) * W)), int(round((keep[1] - r[1]) / (r[3] - r[1]) * H))
    kx1, ky1 = int(round((keep[2] - r[0]) / (r[2] - r[0]) * W)), int(round((keep[3] - r[1]) / (r[3] - r[1]) * H))
    k = np.zeros((H, W), F32)
    k[ky0:ky1, kx0:kx1] = 1
    if feather > 0:
        k = cv2.erode(k, np.ones((feather, feather), np.uint8))
        k = cv2.GaussianBlur(k, (0, 0), feather / 2.0)
    f0 = clip[0].astype(F32)

    def frames(ra=0, rb=None):
        for f in clip[ra:rb]:
            yield np.clip(f0 + (f.astype(F32) - f0) * k[..., None], 0, 255).astype(np.uint8)
    m = np.asarray(Image.open(fdir / src['mask']).convert('L').resize((W, H))).astype(F32) / 255 * k
    variant = {'name': vname, 'rect': list(src['rect']), 'video': vname + '.mp4', 'mask': vname + '_mask.png'}
    if slot == 'night' and not any(src is q for q in (a['media'].get('night') if isinstance(a['media'].get('night'), list) else [])):
        variant['lit'] = 'day'                                    # свет дневного ролика: ночью — тон дневного (движок, e2.0.45)
    cur = a['media'].get(slot)
    cur = cur if isinstance(cur, list) else []
    a['media'][slot] = [q for q in cur if q.get('name') != vname] + [variant]
    check_cfg(bdir, cfg)
    if dry:
        if not quiet:
            print('[dry-run] %s → %s.%s: keep %r, маска %.1f %% окна' % (src_name, aid, slot, keep, 100 * float((m > 0.5).mean())))
        return variant
    tmp = Path(tempfile.mkdtemp(prefix='stanok-cut-'))
    parts = encode_parts(frames, len(clip), (W, H), fps, tmp / 'parts')
    rep = encode_final(parts, fps, tmp / (vname + '.mp4'), tmp / (vname + '.webm'))
    _png_l(m).save(tmp / (vname + '_mask.png'), optimize=True)
    for fn in (vname + '.mp4', vname + '.webm', vname + '_mask.png'):
        shutil.copyfile(tmp / fn, fdir / (fn + '.tmp'))
        os.replace(fdir / (fn + '.tmp'), fdir / fn)
    shutil.rmtree(tmp, ignore_errors=True)
    variant['end'] = clip_end(fdir / (vname + '.mp4'), fdir / (vname + '_mask.png'))[0]
    save_cfg(bdir, cfg, fdir)
    if not quiet:
        print('%s → %s (%s.%s): вне keep — кадр 0 ролика; mp4 %d КБ, маска %.1f %% окна, end %.2f с' % (src_name, vname, aid, slot, rep['mp4_kb'], 100 * float((m > 0.5).mean()), variant['end']))
    return variant


def window_motion(clip, mask=None, free=(False, False, False, False)):
    """G21 «движение героя целиком внутри окна и маски» (отзыв Нарека 28.11: фотограф наклоняется, а его верх остаётся на месте — тело
    ходит за краем окна, там стоит рисунок). clip — кадры ролика героя (BGR, окно целиком), mask — маска 0..1 размера кадра или None,
    free — стороны окна, прижатые к краю кадра (там продолжение не видно). Возвращает (проблемы, числа)."""
    H, W = clip[0].shape[:2]
    G = np.stack([cv2.GaussianBlur(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY), (5, 5), 0) for f in clip[::2]]).astype(F32)
    mv = (np.abs(G - G[0]).max(0) > WIN_MOVE_THR).astype(np.uint8)
    mv = cv2.morphologyEx(mv, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    n, lab, stats, _ = cv2.connectedComponentsWithStats(mv, 8)
    big = np.zeros((H, W), bool)
    parts = [i for i in range(1, n) if stats[i, 4] >= WIN_PART_MIN * H * W]
    for i in parts:
        big |= lab == i
    b = max(3, int(round(WIN_EDGE_BAND * H)))

    def run(v):
        best = cur = 0
        for x in v:
            cur = cur + 1 if x else 0
            best = max(best, cur)
        return best / max(1, len(v))
    sides = {'слева': (big[:, :b].any(1), free[0]), 'сверху': (big[:b].any(0), free[1]), 'справа': (big[:, -b:].any(1), free[2]), 'снизу': (big[-b:].any(0), free[3])}
    num = {'move': round(float(big.mean()), 4), 'edge': {k: round(run(v), 3) for k, (v, _) in sides.items()}}
    if big.any():
        yy, xx = np.where(big)
        num['box'] = [int(xx.min()), int(yy.min()), int(xx.max()) + 1, int(yy.max()) + 1]
        num['row'] = int(big.sum(1).argmax())                         # строка, где пятно движения шире всего
    probs = []
    for k, (v, fr) in sides.items():
        if not fr and num['edge'][k] >= WIN_EDGE_RUN:
            probs.append('движение героя упирается в край окна %s (сплошь %.0f %% стороны, можно < %.0f %%) — герой продолжается за окном, '
                         'там стоит рисунок: двойник. Окно — по полному размаху движения (новый вход Veo во весь рост), не уже'
                         % (k, 100 * num['edge'][k], 100 * WIN_EDGE_RUN))
    if mask is not None and parts:
        outs = []
        for i in parts:
            q = lab == i
            outs.append(float((mask[q] < 0.5).mean()))
        num['out'] = round(max(outs), 3)
        if num['out'] > WIN_OUT_MAX:
            probs.append('маска режет движение: %.0f %% точек движущегося пятна вне маски (можно ≤ %.0f %%) — там виден неподвижный рисунок'
                         % (100 * num['out'], 100 * WIN_OUT_MAX))
    return probs, num


def gate_window(bdir, frames=None, cfg=None):
    """G21 (файлы): каждый ролик героя в frames/ — движение целиком внутри окна и маски (window_motion). Возвращает (проблемы, строки)."""
    cfg = cfg or load_cfg(bdir)[0]
    fdir = si.frames_dir(bdir)
    probs, rows = [], []
    for f in cfg.get('frames', []):
        nm = f.get('name')
        if frames and nm not in frames:
            continue
        for a in ((f.get('effects') or {}).get('actors') or {}).get('list', []):
            for sl, m in (a.get('media') or {}).items():
                for q in ([m] if isinstance(m, dict) else (m if isinstance(m, list) else [])):
                    if not q.get('video') or not (fdir / q['video']).is_file():
                        continue
                    clip, _ = read_clip(fdir / q['video'], None, 'G21')
                    H, W = clip[0].shape[:2]
                    mk = None
                    if q.get('mask') and (fdir / q['mask']).is_file():
                        mk = np.array(Image.open(fdir / q['mask']).convert('L').resize((W, H), Image.BILINEAR)).astype(F32) / 255
                    r = q.get('rect') or a.get('rect')
                    free = (r[0] <= 0.001, r[1] <= 0.001, r[2] >= 0.999, r[3] >= 0.999)
                    p, num = window_motion(clip, mk, free)
                    rows.append(dict(num, frame=nm, actor=a.get('id'), slot=sl, name=q.get('name')))
                    probs += ['кадр %s, герой «%s», %s (%s): %s' % (nm, a.get('id'), sl, q.get('name'), x) for x in p]
    return probs, rows


def selftest_window(bdir):
    """Красные случаи G21 без браузера: (1) окно режет героя — ролик, где движущееся пятно уходит за верх окна (верхняя половина
    настоящего ролика здания, сдвинутая вверх: пятно ложится на край); (2) маска режет движение — маска обнулена на половине окна."""
    cfg = load_cfg(bdir)[0]
    fdir = si.frames_dir(bdir)
    for f in cfg.get('frames', []):
        for a in ((f.get('effects') or {}).get('actors') or {}).get('list', []):
            q = next((v for v in (a.get('media') or {}).get('day') or [] if isinstance(v, dict) and v.get('video')), None)
            if not q or not (fdir / q['video']).is_file():
                continue
            clip, _ = read_clip(fdir / q['video'], None, 'G21')
            H, W = clip[0].shape[:2]
            num = window_motion(clip, None)[1]
            if not num.get('box'):
                continue
            top = num['row']                                          # всё, что выше самой широкой строки движения, уходит за окно
            cut = [np.ascontiguousarray(x[top:]) for x in clip]       # кадр начинается с верха движения — герой «за окном» сверху
            res = [('G21', 'окно режет героя сверху (ролик %s обрезан по самой широкой строке движения)' % q['name'], any('край окна сверху' in p for p in window_motion(cut, None)[0]))]
            mk = np.ones((H, W), F32)
            mk[:, : W // 2] = 0
            res.append(('G21', 'маска обнулена на левой половине окна (%s)' % q['name'], any('маска режет' in p for p in window_motion(clip, mk)[0])))
            return res
    return [('G21', 'у здания нет роликов героев — самопроверка ПРОПУЩЕНА', None)]


def selftest_timing(bdir):
    """Красный случай G14: окно ролика в json длиннее самого ролика на 2 с (так бывает, когда ролик пересобрали, а json правили руками)."""
    cfg = load_cfg(bdir)[0]
    res = []
    for f in cfg.get('frames', []):
        sh = (f.get('effects') or {}).get('show') or {}
        if sh.get('type') == 'video' and sh.get('video'):
            bad = json.loads(json.dumps(cfg))
            g = next(q for q in bad['frames'] if q['name'] == f['name'])['effects']['show']
            g['video']['t'] = [g['video']['t'][0], g['video']['t'][1] + 2.0]
            g['dur'] = g.get('dur', 12) + 2.0
            p = gate_timing(bdir, [f['name']], bad)[0]
            res.append(('G14', 'кадр %s: video.t длиннее ролика на 2 с' % f['name'], any('не сходятся с длиной ролика' in q for q in p)))
            break
    if not res:
        res.append(('G14', 'у здания нет шоу-ролика — самопроверка ПРОПУЩЕНА', None))
    return res


# ---------------------------------------------------------------- сверка двух роликов (доказательство: шоу станка = живому шоу)
def compare_videos(a, b, step=1):
    """Покадровая сверка двух роликов одного размера: средняя разница кадра (уровни 0..255), PSNR, доля пикселей с разницей > 16.
    Возвращает числа: худший кадр и среднее."""
    ca, cb = Reader(a), Reader(b)
    na, nb = ca.n, cb.n
    mean, psnr, share, n, worst = [], [], [], 0, (0.0, -1)
    while True:
        oa, fa = ca.read()
        ob, fb = cb.read()
        if not oa or not ob:
            break
        if n % step == 0:
            if fa.shape != fb.shape:
                raise ActorError('ролики разного размера: %s и %s' % (fa.shape, fb.shape), 'сверка')
            d = np.abs(fa.astype(F32) - fb.astype(F32))
            m = float(d.mean())
            mean.append(m)
            psnr.append(float(10 * np.log10(255.0 ** 2 / max(1e-9, float((d ** 2).mean())))))
            share.append(float((d.max(-1) > 16).mean()))
            if m > worst[0]:
                worst = (m, n)
        n += 1
    ca.release()
    cb.release()
    return {'frames_a': na, 'frames_b': nb, 'compared': len(mean), 'step': step, 'read': n, 'mean_diff': round(float(np.mean(mean)), 3), 'max_frame_diff': round(worst[0], 3),
            'worst_frame': worst[1], 'psnr_mean': round(float(np.mean(psnr)), 2), 'psnr_min': round(float(np.min(psnr)), 2),
            'share_over16_mean': round(float(np.mean(share)), 5), 'share_over16_max': round(float(np.max(share)), 5)}


SAME_MEAN, SAME_WORST, SAME_PSNR_MIN = 2.0, 4.0, 32.0     # «тот же ролик»: разница сжатия (crf 18–23) — меньше; другой герой, сдвиг, другой тайминг — больше


def same_video(r):
    """Порог «тот же ролик» для сверки шоу станка с живым шоу: те же кадры, средняя разница ≤ 2 уровней, худший кадр ≤ 4, PSNR ≥ 32 dB."""
    probs = []
    if r['frames_a'] != r['frames_b'] or r.get('read', r['frames_a']) != r['frames_a']:
        probs.append('разное число кадров: %d и %d (сверено %d)' % (r['frames_a'], r['frames_b'], r['compared']))
    if r['mean_diff'] > SAME_MEAN:
        probs.append('средняя разница %.3f > %.1f уровня' % (r['mean_diff'], SAME_MEAN))
    if r['max_frame_diff'] > SAME_WORST:
        probs.append('худший кадр %d: разница %.3f > %.1f уровня' % (r['worst_frame'], r['max_frame_diff'], SAME_WORST))
    if r['psnr_min'] < SAME_PSNR_MIN:
        probs.append('худший PSNR %.2f < %.0f dB' % (r['psnr_min'], SAME_PSNR_MIN))
    return probs


# ---------------------------------------------------------------- clip: удачный отрезок и зона героя из сырого ролика
def cut_clip(video, out, crop=None, seg=None, crf=12):
    """Из сырого ролика Veo — только свой отрезок (seg = (с0, с1)) и своя зона (crop = (x, y, w, h) в пикселях ролика): урок s21 «из ролика
    брать только зону своего героя и удачный отрезок». Пиксели не меняются, только обрезка; кодирование почти без потерь (crf 12)."""
    frames, fps = read_clip(video, seg, 'clip')
    H, W = frames[0].shape[:2]
    if crop:
        x, y, w, h = [int(round(float(q))) for q in crop]
        if x < 0 or y < 0 or x + w > W or y + h > H or w < 16 or h < 16:
            raise ActorError('окно вылезло за кадр ролика: %d,%d %d×%d при ролике %d×%d' % (x, y, w, h, W, H), 'clip')
        w, h = w // 2 * 2, h // 2 * 2
        frames = [np.ascontiguousarray(f[y:y + h, x:x + w]) for f in frames]
    else:
        w, h = W // 2 * 2, H // 2 * 2
        frames = [np.ascontiguousarray(f[:h, :w]) for f in frames]
    tmp = Path(tempfile.mkdtemp(prefix='stanok-clip-'))
    parts = encode_parts(lambda ra, rb: iter(frames[ra:rb]), len(frames), (w, h), fps, tmp / 'parts')
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    encode_final(parts, fps, mp4=out, crf=crf)
    return {'file': str(out), 'frames': len(frames), 'fps': fps, 'size': [w, h], 'len_s': round(len(frames) / fps, 3)}


# ---------------------------------------------------------------- config: настройки здания одной командой, только через схему
def _seg_find(node, seg, path):
    """Шаг по пути настроек: ключ блока; в списке — номер, либо id / name элемента (кадр, герой, вариант)."""
    if isinstance(node, dict):
        return node, seg
    if isinstance(node, list):
        if seg.lstrip('-').isdigit() and -len(node) <= int(seg) < len(node):
            return node, int(seg)
        for i, q in enumerate(node):
            if isinstance(q, dict) and seg in (q.get('id'), q.get('name')):
                return node, i
        raise ActorError('%s: в списке нет элемента «%s» (есть: %s)' % (path, seg, ', '.join(str(q.get('id') or q.get('name') or i) if isinstance(q, dict) else str(i)
                                                                                                   for i, q in enumerate(node))), 'config')
    raise ActorError('%s: «%s» — внутрь значения %r зайти нельзя' % (path, seg, node), 'config')


def cfg_path(cfg, path, create=False):
    """Путь настроек «a.b.c» → (родитель, ключ). Первый шаг — имя кадра (pogos_b.effects.show.dur) или ключ верхнего уровня
    (effects.weather.snow.accumS, look.sunSide). Возвращает ещё имя кадра (или None)."""
    segs = [q for q in str(path).split('.') if q != '']
    if not segs:
        raise ActorError('пустой путь настроек', 'config')
    frame = None
    node = cfg
    if any(f.get('name') == segs[0] for f in cfg.get('frames', [])):
        frame = segs[0]
        node = next(f for f in cfg['frames'] if f.get('name') == frame)
        segs = segs[1:]
        if not segs:
            raise ActorError('после имени кадра нужен ключ, например %s.effects.show.dur' % frame, 'config')
    done = frame or ''
    for i, sg in enumerate(segs[:-1]):
        par, key = _seg_find(node, sg, done or '(верх)')
        if isinstance(par, dict) and key not in par:
            if not create:
                raise ActorError('%s: ключа «%s» нет (есть: %s)' % (done or '(верх)', sg, ', '.join(sorted(par))), 'config')
            par[key] = {}
        node = par[key]
        done = (done + '.' if done else '') + sg
    par, key = _seg_find(node, segs[-1], done or '(верх)')
    return par, key, frame


def config(bdir, op, path=None, value=None, dry=False, quiet=False):
    """stanok config: get <путь> · set <путь> <значение JSON> · unset <путь> · check. Запись — только если новые настройки проходят схему
    (ключи, типы, диапазоны; у готового здания — и правила полноты) и гейт G14 (тайминги шоу = длине ролика). Красное — на диск ничего
    не пишется, первая строка «ОШИБКА building.json: …». Возвращает новое значение (get — текущее; check — список замечаний черновика)."""
    cfg, p = load_cfg(bdir)
    fdir = si.frames_dir(bdir)
    if op == 'check':
        notes = check_cfg(bdir, cfg, fdir if fdir.is_dir() else None)
        bad, n = gate_timing(bdir, None, cfg)
        if bad:
            raise ActorError('тайминги не сходятся с роликами:\n   - ' + '\n   - '.join(bad), 'config')
        if not quiet:
            print('настройки %s: схема %s; роликов сверено с таймингами: %d' % (p.name, 'зелёная — здание готово к сборке' if not notes else
                                                                                 'черновика зелёная; до сборки осталось %d:' % len(notes), n))
            for q in notes[:20]:
                print('   · ' + q)
        return notes
    if not path:
        raise ActorError('нужен путь настроек, например pogos_b.effects.show.dur', 'config')
    if op == 'get':
        par, key, _ = cfg_path(cfg, path)
        if isinstance(par, dict) and key not in par:
            raise ActorError('%s: ключа нет (есть: %s)' % (path, ', '.join(sorted(par))), 'config')
        if not quiet:
            print(json.dumps(par[key], ensure_ascii=False, indent=1))
        return par[key]
    if op not in ('set', 'unset'):
        raise ActorError('действие %s (есть: get, set, unset, check)' % op, 'config')
    par, key, frame = cfg_path(cfg, path, create=(op == 'set'))
    old = par[key] if (isinstance(par, list) or key in par) else None
    if op == 'set':
        if value is None:
            raise ActorError('set: нужно значение (JSON: число, true, "строка", [список], {блок})', 'config')
        try:
            new = json.loads(value) if isinstance(value, str) else value
        except json.JSONDecodeError:
            new = value                                           # не JSON — значит строка как есть
        par[key] = new
    else:
        if isinstance(par, dict) and key not in par:
            raise ActorError('%s: ключа нет — убирать нечего' % path, 'config')
        new = None
        del par[key]
    notes = check_cfg(bdir, cfg, fdir if fdir.is_dir() else None)
    bad = gate_timing(bdir, [frame] if frame else None, cfg)[0]
    if bad:
        raise ActorError('после правки тайминги не сходятся с роликом — на диск ничего не записано:\n   - ' + '\n   - '.join(bad), 'config')
    if not dry:
        save_cfg(bdir, cfg, fdir if fdir.is_dir() else None)
    if not quiet:
        print('%s%s: %s → %s%s' % ('[dry-run] ' if dry else '', path, json.dumps(old, ensure_ascii=False), 'убрано' if op == 'unset' else json.dumps(new, ensure_ascii=False),
                                   '' if not notes else ' (здание в работе: до сборки осталось замечаний — %d, stanok config … check)' % len(notes)))
    return new


# ---------------------------------------------------------------- channel: пакет контента здания для монтажа роликов
CHANNEL_VERSIONS = (('day', '', 'рисунок, день'), ('sunset', '_sunset', 'рисунок, закат'), ('night', '_night', 'рисунок, ночь'))
CHANNEL_NOTE = ('<кадр>_snow.webp — МАСКА снега для движка, не рисунок: в пакет не идёт; «снег» и «дождь» для ролика — съёмкой сайта. '
                'Ролики героев — окно кадра (rect в долях кадра) + маска; шоу — рамка rect, 24 к/с: скорости ×1,25 · ×2,5 · ×5 (целый шаг отбора кадров).')


def channel_items(bdir, frames=None):
    """Что едет в пакет: рисунки кадров (день, закат, ночь), ролики шоу, ролики и картинки героев. Гейт: каждый файл из настроек обязан
    существовать, ролики читаются. Возвращает (список записей, проблемы)."""
    cfg, _ = load_cfg(bdir)
    fdir = si.frames_dir(bdir)
    items, probs = [], []

    def add(fn, kind, frame, **kw):
        p = fdir / fn
        if not p.is_file():
            probs.append('кадр %s: файла %s (%s) нет в %s' % (frame, fn, kind, fdir))
            return
        it = dict({'file': fn, 'kind': kind, 'frame': frame}, **{k: v for k, v in kw.items() if v is not None})
        if fn.endswith('.mp4'):
            vi = video_info(p)
            if vi['frames'] < 2:
                probs.append('кадр %s: ролик %s не читается' % (frame, fn))
                return
            it.update({'size': vi['size'], 'fps': round(vi['fps'], 3), 'frames': vi['frames'], 'len_s': round(vi['len_s'], 3)})
        else:
            it['size'] = list(Image.open(p).size)
        items.append(it)
    for f in cfg.get('frames', []):
        nm = f.get('name')
        if frames and nm not in frames:
            continue
        for ver, suf, about in CHANNEL_VERSIONS:
            if ver == 'day' or (fdir / (nm + suf + '.webp')).is_file():
                add(nm + suf + '.webp', 'frame', nm, version=ver, about=about, caption=(f.get('caption') or {}).get('ru'))
        fx = f.get('effects') or {}
        sh = fx.get('show') or {}
        if sh.get('type') == 'video' and sh.get('video'):
            v = sh['video']
            add(v['video'], 'show', nm, rect=v.get('rect'), show={'dur': sh.get('dur'), 't': v.get('t')}, about='шоу «до и после»')
        for a in (fx.get('actors') or {}).get('list', []):
            for sl, m in (a.get('media') or {}).items():
                for q in ([m] if isinstance(m, dict) else (m if isinstance(m, list) else [])):
                    for key, kind in (('video', 'actor'), ('mask', 'actor-mask'), ('image', 'actor-image')):
                        if q.get(key) and not any(it['file'] == q[key] for it in items):
                            add(q[key], kind, nm, actor=a.get('id'), slot=sl, rect=q.get('imageRect') if key == 'image' and q.get('imageRect') else q.get('rect', a.get('rect')),
                                hours=q.get('hours'), emotion=bool(a.get('emotion')) or None)
    return items, probs


def channel(bdir, out=None, frames=None, dry=False, quiet=False):
    """stanok channel: пакет контента здания → content/raw/<slug>/ (рисунки, ролики героев, шоу, index.json с размерами, длиной, rect,
    таймингами и sha256). Файлы — копии байт в байт. Красное (нет файла из настроек, тайминги шоу не сходятся с роликом, копия не
    совпала) — пакет не пишется / считается негодным. Прежний файл с тем же именем и другим содержимым уезжает в _old/ (не удаляется)."""
    b = si.bpath(bdir)
    fdir = si.frames_dir(bdir)
    out = Path(out) if out else ROOT / 'content' / 'raw' / b.name
    items, probs = channel_items(bdir, frames)
    probs += gate_timing(bdir, frames)[0]
    if not any(it['kind'] == 'frame' for it in items):
        probs.append('в пакете нет ни одного рисунка кадра')
    if probs:
        raise ActorError('пакет контента %s — гейты красные, ничего не записано:\n   - %s' % (b.name, '\n   - '.join(probs)), 'channel')
    for it in items:
        it['sha256'] = sha((fdir / it['file']).read_bytes())
    cfg = load_cfg(bdir)[0]
    index = {'schema': 1, 'slug': b.name, 'source': str(bdir), 'frameSize': (cfg.get('look') or {}).get('frameSize'), 'note': CHANNEL_NOTE, 'items': items}
    kinds = {}
    for it in items:
        kinds[it['kind']] = kinds.get(it['kind'], 0) + 1
    if dry:
        if not quiet:
            print('[dry-run] пакет контента %s → %s: %s — файлы не тронуты' % (b.name, out, ', '.join('%s %d' % kv for kv in sorted(kinds.items()))))
        return index
    out.mkdir(parents=True, exist_ok=True)
    moved = 0
    for it in items:
        dst, data = out / it['file'], (fdir / it['file']).read_bytes()
        if dst.is_file():
            if dst.read_bytes() == data:
                continue
            (out / '_old').mkdir(exist_ok=True)
            shutil.move(str(dst), str(out / '_old' / ('%s.%s%s' % (dst.stem, sha(dst.read_bytes())[:8], dst.suffix))))
            moved += 1
        tmp = out / (it['file'] + '.tmp')
        tmp.write_bytes(data)
        os.replace(tmp, dst)
    tmp = out / 'index.json.tmp'
    tmp.write_text(json.dumps(index, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    os.replace(tmp, out / 'index.json')
    bad = channel_check(out)
    if bad:
        raise ActorError('пакет контента записан с ошибкой:\n   - ' + '\n   - '.join(bad), 'channel')
    if not quiet:
        print('пакет контента %s → %s: %s; index.json%s' % (b.name, out, ', '.join('%s %d' % kv for kv in sorted(kinds.items())), '; прежних файлов в _old/: %d' % moved if moved else ''))
    return index


def channel_check(out):
    """Гейт пакета контента: каждый файл из index.json на месте, байт в байт тот, что записан (sha256), ролики той же длины."""
    out = Path(out)
    ip = out / 'index.json'
    if not ip.is_file():
        return ['в %s нет index.json — это не пакет станка' % out]
    probs = []
    for it in json.loads(ip.read_text(encoding='utf-8')).get('items', []):
        p = out / it['file']
        if not p.is_file():
            probs.append('файла %s нет в пакете' % it['file'])
        elif sha(p.read_bytes()) != it.get('sha256'):
            probs.append('файл %s не тот, что записан в index.json (sha256) — пакет собран не станком или изменён' % it['file'])
        elif it['file'].endswith('.mp4') and video_info(p)['frames'] != it.get('frames'):
            probs.append('ролик %s: кадров %d, в index.json — %s' % (it['file'], video_info(p)['frames'], it.get('frames')))
    return probs
