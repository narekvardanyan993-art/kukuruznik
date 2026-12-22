#!/usr/bin/env python3
"""cut_best — студийный вырез здания (правило R14-2, A-ПРАВИЛА14, 20.12).

Сравнение на 5 зданиях (Космос-башня ×2 ракурса, кинотеатр «Москва» 1936, портал 1930, Петра и Павла 1927):
лучшая бесплатная модель — birefnet-general (MIT, rembg). Запас — birefnet-general-lite (MIT, в 2 раза быстрее,
но на мелком здании отдала пустую маску). isnet/u2net — хуже на архиве. bria-rmbg — НЕ брать (лицензия
некоммерческая). ben3 — сильная, но лицензию проверить; по умолчанию выключена.

Конвейер: модель (фото ≤1600 px) → главный кусок ЦЕЛИКОМ (мосты не режем — иначе теряется колокольня)
→ убрать волоски тоньше 6 px → закрыть мелкие дыры (<0,2 %) → перо 1 px + поджатие ореола → цвет края от тела
→ гейт R14-2 (+ согласие двух моделей). Красный → вырез НЕ делаем, отдаём фото целиком (карточка).

  python3 tools/cut_best.py фото.jpg вырез.png [--models birefnet-general,birefnet-general-lite] [--target-h 900]
Код возврата: 0 вырез, 3 фото-карточка. Зависимости: pip install "rembg[cpu]" scipy pillow.
Память: одна модель за раз (3 сразу = нехватка памяти в облаке).
"""
import json, os, sys
import numpy as np
from PIL import Image
from scipy import ndimage as nd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from studio_rules14 import cut_gate, agreement

DEFAULT = ['birefnet-general', 'birefnet-general-lite']
RANK = {'green': 0, 'yellow': 1, 'red': 2}


def model_mask(im, model, cap=1600):
    from rembg import remove, new_session
    W, H = im.size; k = min(1.0, cap / max(W, H))
    sm = im.resize((int(W * k), int(H * k)), Image.LANCZOS) if k < 1 else im
    s = new_session(model)
    a = remove(sm, session=s, only_mask=True).resize((W, H), Image.BILINEAR)
    del s
    return np.asarray(a).astype(np.float32) / 255

def clean(m, hair=3):
    """главный кусок целиком (не режем мосты — режет колокольни), убрать только волоски/крошки тоньше 2*hair px, мелкие дыры (окна) закрыть"""
    b = m > 0.5
    if b.sum() == 0:
        return m * 0
    big = lambda x: (lambda lab, n: lab == 1 + int(np.argmax(nd.sum(x, lab, range(1, n + 1)))) if n else x)(*nd.label(x))
    b = big(b)
    st = np.hypot(*np.mgrid[-hair:hair + 1, -hair:hair + 1]) <= hair
    b = big(nd.binary_opening(b, structure=st))
    filled = nd.binary_fill_holes(b); holes = filled & ~b
    lab, n = nd.label(holes)
    if n:
        sz = nd.sum(holes, lab, range(1, n + 1))
        b |= np.isin(lab, 1 + np.where(sz < 0.002 * b.sum())[0])
    return (np.clip(m, 0, 1) * b + (b & (m <= 0.5)) * 0.6).astype(np.float32)


def refine(a, rgb=None, soft=1.0):
    """лёгкое перо 1 px + поджатие ореола 1 px (guided filter снят: делал край мягче и рванее, см. A-ПРАВИЛА14)"""
    q = nd.gaussian_filter((a > 0.5).astype(np.float32) * 0.5 + np.clip(a, 0, 1) * 0.5, soft)
    q = np.clip((q - 0.5) * 2.0 + 0.5, 0, 1)
    return np.minimum(q, nd.grey_erosion(q, size=(3, 3)) * 0.5 + q * 0.5).astype(np.float32)


def decontam(rgb, a):
    """цвет края берём у тела (убирает цветной ореол неба/фона)"""
    im = rgb.astype(np.float32); inner = (a > 0.95).astype(np.float32)
    den = nd.uniform_filter(inner, 15) + 1e-6
    mean = np.stack([nd.uniform_filter(im[..., c] * inner, 15) / den for c in range(3)], -1)
    w = np.clip((1 - a) * 2, 0, 1)[..., None] * (den[..., None] > 0.05)
    return (im * (1 - w) + mean * w).clip(0, 255).astype(np.uint8)



def cut_best(path, models=DEFAULT, masks=None, target_h=None):
    """masks: {модель: сырая маска} — если уже посчитаны. Возвращает dict(kind='cut'|'card', model, col, why, rgba)."""
    rgb = np.asarray(Image.open(path).convert('RGB'))
    im = Image.fromarray(rgb)
    tries = {}
    for m in models:
        raw = masks[m] if masks and m in masks else model_mask(im, m)
        a = refine(clean(raw))
        col, why, met = cut_gate(a, rgb, target_h=target_h)
        tries[m] = dict(alpha=a, col=col, why=why, met=met)
    if len(tries) > 1:
        ag = agreement({k: v['alpha'] for k, v in tries.items()})
        for k, v in tries.items():
            v['agree'] = ag[k]
            if ag[k] < 0.75 and v['col'] == 'green':
                v['col'] = 'yellow'; v['why'].append(f'модели не согласны (IoU {ag[k]}) — проверь глазами, не потерян ли кусок')
    best = min(tries, key=lambda k: (RANK[tries[k]['col']], models.index(k)))
    b = tries[best]
    out = dict(model=best, col=b['col'], why=b['why'], metrics=b['met'],
               all={k: dict(col=v['col'], why=v['why'], agree=v.get('agree')) for k, v in tries.items()})
    if b['col'] == 'red':
        out.update(kind='card', rgba=None)
    else:
        out.update(kind='cut', rgba=np.dstack([decontam(rgb, b['alpha']), (b['alpha'] * 255).astype(np.uint8)]))
    return out


def main():
    if len(sys.argv) < 3:
        print(__doc__); return 2
    src, dst = sys.argv[1], sys.argv[2]
    ms = sys.argv[sys.argv.index('--models') + 1].split(',') if '--models' in sys.argv else DEFAULT
    th = int(sys.argv[sys.argv.index('--target-h') + 1]) if '--target-h' in sys.argv else None
    r = cut_best(src, ms, target_h=th)
    if r['kind'] == 'cut':
        Image.fromarray(r['rgba']).save(dst)
    print(json.dumps({k: v for k, v in r.items() if k != 'rgba'}, ensure_ascii=False, indent=1))
    return 0 if r['kind'] == 'cut' else 3


if __name__ == '__main__':
    sys.exit(main())
