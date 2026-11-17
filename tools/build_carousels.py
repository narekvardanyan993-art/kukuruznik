#!/usr/bin/env python3
"""TikTok-карусели «что здесь было»: 1080×1920 JPG → content/carousels/<имя>/NN.jpg + caption.txt.

Только готовые рисунки и фото проекта с известными авторами; ничего не рисуется кодом, кроме
подложки и текста. Армянский текст — из content/vo/*-story-*.txt (черновики озвучки), вычитать Нареку.
Запуск: python3 tools/build_carousels.py [kukuruznik|lenin|pogos]
"""
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "content" / "carousels"
W, H = 1080, 1920
FONT_ARM = "/System/Library/Fonts/SFArmenian.ttf"
FONT_OTHER = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
FONT_LAT = "/System/Library/Fonts/Supplemental/Georgia Bold.ttf"

KUK = "kukuruznik/gallery/"
LEN = "tests/lenin/"
POG = "tests/pogos-petros/frames/"
DEM = "լուսանկարը՝ Karen Demirchyan Museum / Wikimedia Commons, CC BY-SA 4.0"
AMP = "լուսանկարը՝ Armenian Museum of Photo and Video Materials / Wikimedia Commons, CC BY-SA 2.0"
DRAW = "նկարը՝ Չկա (chka.am)"

# (картинка, текст hy, подпись автора, фокус по y 0..1 или (cx,cy,zoom))
CAROUSELS = {
    "kukuruznik": [
        (KUK + "hillview.webp", "Կուկուռուզնիկը հիշո՞ւմ ես", DEM, (0.5, 0.45, 1.0)),
        (KUK + "design-plan.webp", "Նրա մակետը պահածոյի կափարիչներից էին սարքել", DEM, (0.5, 0.5, 1.0)),
        (KUK + "facade.webp", "1979-ին Երիտասարդական պալատը բացվեց", DEM, (0.5, 0.4, 1.0)),
        (KUK + "facade.webp", "Վերևի հարկը պտտվում էր՝ ժամը մեկ պտույտ", DEM, (0.5, 0.25, 1.9)),
        (KUK + "bar.webp", "Այստեղ էր Սովետի առաջին պաշտոնական դիսկոտեկը", DEM, (0.5, 0.5, 1.0)),
        (KUK + "entrance-1999.webp", "2006-ին քանդեցին, իսկ խոստացված հյուրանոցն այդպես էլ չկա", "լուսանկարը՝ Raffi Kojian / Wikimedia Commons, CC BY 4.0", (0.5, 0.4, 1.0)),
        (KUK + "hillview.webp", None, DEM, (0.5, 0.45, 1.0)),
    ],
    "lenin": [
        (LEN + "frames/lenin_1.webp", "Այս հրապարակը ճանաչո՞ւմ ես", DRAW, (0.5, 0.5, 1.0)),
        (LEN + "frames/lenin_2.webp", "Թամանյանը այս տեղը նախապես թողել էր արձանի համար", DRAW, (0.5, 0.5, 1.0)),
        (LEN + "gallery/lenin-1940s.webp", "1940-ին Մերկուրովի արձանը բացվեց", "լուսանկարը՝ հեղինակն անհայտ է, 1940-ականներ, PD-Armenia / Wikimedia Commons", (0.5, 0.45, 1.0)),
        (LEN + "gallery/stamp-1978.webp", "Շքերթներին ամբիոնի վրա կանգնում էին ղեկավարները", "ԽՍՀՄ փոստ, 1978, ձևավորումը՝ Ն. Չերկասովա, PD / Wikimedia Commons", (0.5, 0.5, 1.0)),
        (LEN + "gallery/removal-1991-crane.webp", "1991-ին արձանը կռունկով բարձրացրին պատվանդանից", AMP, (0.5, 0.5, 1.0)),
        (LEN + "gallery/removal-1991-truck.webp", "Արձանը տարան, գլուխն էլ առանձին պահեստ ուղարկեցին", AMP, (0.5, 0.5, 1.0)),
        (LEN + "gallery/removal-1991-square.webp", "Դատարկ պատվանդանը կանգնած մնաց ևս հինգ տարի", AMP, (0.5, 0.5, 1.0)),
        (LEN + "frames/lenin_6.webp", None, DRAW, (0.5, 0.5, 1.0)),
    ],
    "pogos": [
        (POG + "pogos_f.webp", "Այս կինոթատրոնի տեղում եկեղեցի էր կանգնած", DRAW, (0.5, 0.5, 1.0)),
        (POG + "pogos_b.webp", "Նրան վերագրում են հինգերորդ–վեցերորդ դարերին", DRAW, (0.5, 0.5, 1.0)),
        (POG + "pogos_a.webp", "Թամանյանը գրեց՝ հուշարձանը պետք է պահպանել", DRAW, (0.5, 0.5, 1.0)),
        (POG + "pogos_c.webp", "Բայց 1930–1931-ին եկեղեցին քանդեցին", DRAW, (0.5, 0.5, 1.0)),
        (POG + "pogos_e.webp", "Քանդելիս խորանում վեց շերտ որմնանկար գտան", DRAW, (0.5, 0.5, 1.0)),
        (POG + "pogos_b_night.webp", "Մենք այն նորից կենդանացրինք", DRAW, (0.5, 0.5, 1.0)),
        (POG + "pogos_b_sunset.webp", None, DRAW, (0.5, 0.5, 1.0)),
    ],
}

CAPTIONS = {
    "kukuruznik": (
        "Կուկուռուզնիկը հիշո՞ւմ ես։ Նրա մակետը պահածոյի կափարիչներից էին սարքել։ 1979-ին բացվեց Երիտասարդական պալատը, վերևի հարկը ժամում մեկ պտույտ էր անում։ "
        "2006-ին քանդեցին, իսկ խոստացված հյուրանոցն այդպես էլ չկա։ Չկա, բայց կա՝ chka.am",
        "Լուսանկարներ՝ Karen Demirchyan Museum / Wikimedia Commons (CC BY-SA 4.0); Raffi Kojian / Wikimedia Commons (CC BY 4.0)։ "
        "Ճարտարապետներ՝ Ա. Թարխանյան, Հ. Պողոսյան, Ս. Խաչիկյան։",
        "#Կուկուռուզնիկ #Kukuruznik #Երևան #Yerevan #հինԵրևան #չկա #chkaam #fyp",
    ),
    "lenin": (
        "Այս հրապարակը ճանաչո՞ւմ ես։ Թամանյանը այս տեղը նախապես թողել էր արձանի համար։ 1940-ին բացվեց Մերկուրովի արձանը, 1991-ին այն կռունկով իջեցրին պատվանդանից։ "
        "Դատարկ պատվանդանը կանգնած մնաց ևս հինգ տարի։ Չկա, բայց կա՝ chka.am",
        "Նկարներ՝ Չկա (chka.am)։ Լուսանկարներ՝ 1940-ականներ — հեղինակն անհայտ է (PD-Armenia, Wikimedia Commons); "
        "1991 — Armenian Museum of Photo and Video Materials / Wikimedia Commons (CC BY-SA 2.0); "
        "փոստային նամականիշ 1978 — ԽՍՀՄ փոստ, ձևավորումը՝ Ն. Չերկասովա (PD)։ Արձանագործ՝ Ս. Մերկուրով, հրապարակի հատակագիծ՝ Ա. Թամանյան։",
        "#Երևան #Yerevan #Թամանյան #հինԵրևան #չկա #chkaam #fyp",
    ),
    "pogos": (
        "Այս կինոթատրոնի տեղում եկեղեցի էր կանգնած։ Պողոս-Պետրոսը՝ հինգերորդ–վեցերորդ դարեր։ Թամանյանը գրեց՝ հուշարձանը պետք է պահպանել, բայց 1930–1931-ին եկեղեցին քանդեցին։ "
        "Մենք այն նորից կենդանացրինք։ Այն այլևս չկա, բայց կա՝ chka.am կայքում",
        "Բոլոր նկարները՝ Չկա (chka.am), արխիվային լուսանկարների հիման վրա (արխիվային լուսանկարների հեղինակները անհայտ են, ուստի դրանք չեն օգտագործված)։",
        "#ՊողոսՊետրոս #PoghosPetros #Երևան #Yerevan #հինԵրևան #չկա #chkaam #fyp",
    ),
}


class Mixed:
    """Армянские буквы — SFArmenian (жирный), остальное (цифры, тире, латиница) — Arial Bold."""

    def __init__(self, path, size):
        self.a = ImageFont.truetype(path, size)
        try:
            self.a.set_variation_by_name("Bold")
        except Exception:
            pass
        self.o = ImageFont.truetype(FONT_OTHER, size)

    @staticmethod
    def runs(text):
        out = []
        for ch in text:
            arm = 0x530 <= ord(ch) <= 0x58F
            if out and out[-1][0] == arm:
                out[-1][1] += ch
            else:
                out.append([arm, ch])
        return out

    def font(self, arm):
        return self.a if arm else self.o

    def length(self, text):
        return sum(self.font(a).getlength(t) for a, t in self.runs(text))

    def draw(self, d, x, y, text, fill, centered=True, right=False):
        w = self.length(text)
        x0 = x - w / 2 if centered else (x - w if right else x)
        for a, t in self.runs(text):
            d.text((x0, y), t, font=self.font(a), fill=fill, anchor="la")
            x0 += self.font(a).getlength(t)


def cover(im, size, focus):
    cx, cy, zoom = focus
    w, h = im.size
    s = max(size[0] / w, size[1] / h) * zoom
    nw, nh = int(w * s) + 1, int(h * s) + 1
    im = im.resize((nw, nh), Image.LANCZOS)
    x = min(max(int(cx * nw - size[0] / 2), 0), nw - size[0])
    y = min(max(int(cy * nh - size[1] / 2), 0), nh - size[1])
    return im.crop((x, y, x + size[0], y + size[1]))


def wrap(draw, text, font, maxw):
    lines, cur = [], ""
    for word in text.split():
        t = (cur + " " + word).strip()
        if font.length(t) <= maxw:
            cur = t
        else:
            lines.append(cur)
            cur = word
    lines.append(cur)
    return lines


def shadow_text(base, xy, text, font, fill=(255, 255, 255), anchor="ma"):
    x, y = xy
    right = anchor.startswith("r")
    if isinstance(font, Mixed):
        sh = Image.new("RGBA", base.size, (0, 0, 0, 0))
        font.draw(ImageDraw.Draw(sh), x + 3, y + 5, text, (0, 0, 0, 230), centered=not right, right=right)
        base.alpha_composite(sh.filter(ImageFilter.GaussianBlur(7)))
        font.draw(ImageDraw.Draw(base), x, y, text, fill, centered=not right, right=right)
    else:
        sh = Image.new("RGBA", base.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).text((x + 3, y + 5), text, font=font, fill=(0, 0, 0, 230), anchor=anchor)
        base.alpha_composite(sh.filter(ImageFilter.GaussianBlur(7)))
        ImageDraw.Draw(base).text(xy, text, font=font, fill=fill, anchor=anchor)


def slide(src, text, credit, focus, n, total):
    im = Image.open(ROOT / src).convert("RGB")
    # фон — размытое увеличенное то же изображение; сама картинка целиком (не режем фото)
    bg = cover(im, (W, H), (0.5, 0.5, 1.0)).filter(ImageFilter.GaussianBlur(40))
    base = bg.convert("RGBA")
    if text is None:  # финал: картинка на весь холст, затемнение
        base = cover(im, (W, H), focus).convert("RGBA")
        base.alpha_composite(Image.new("RGBA", (W, H), (0, 0, 0, 120)))
    else:
        base = cover(im, (W, H), focus).convert("RGBA")
        if im.width > im.height:  # широкое фото: целиком по ширине на размытом фоне
            base = bg.convert("RGBA")
            ph = int(W * im.height / im.width)
            base.paste(im.resize((W, ph), Image.LANCZOS), (0, 600 - ph // 2))
        g = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        gd = ImageDraw.Draw(g)
        for y in range(900, H):  # градиент под текст
            a = int(235 * min(1, (y - 900) / 420))
            gd.line([(0, y), (W, y)], fill=(8, 6, 4, a))
        base.alpha_composite(g)
    d = ImageDraw.Draw(base)
    if text is None:
        f1 = ImageFont.truetype(FONT_LAT, 190)
        f2 = Mixed(FONT_ARM, 84)
        shadow_text(base, (W // 2, 760), "chka.am", f1)
        for i, ln in enumerate(wrap(d, "Չկա, բայց կա", f2, W - 160)):
            shadow_text(base, (W // 2, 1010 + i * 100), ln, f2, fill=(255, 226, 160))
        f3 = Mixed(FONT_ARM, 52)
        for i, ln in enumerate(wrap(d, "Երևանի քանդված շենքերը՝ կենդանի նկարներով", f3, W - 200)):
            shadow_text(base, (W // 2, 1150 + i * 64), ln, f3)
    else:
        size = 88 if len(text) < 48 else 78
        f = Mixed(FONT_ARM, size)
        lines = wrap(d, text, f, W - 150)
        lh = int(size * 1.22)
        y0 = 1400 - lh * len(lines)  # низ текста ≈ y 1400 (ниже — кнопки TikTok)
        for i, ln in enumerate(lines):
            shadow_text(base, (W // 2, y0 + i * lh), ln, f)
    # подпись автора мелко сверху (внутри безопасной зоны ниже статус-бара TikTok)
    fc = Mixed(FONT_ARM, 30)
    cl = wrap(d, credit, fc, W - 120)
    for i, ln in enumerate(cl):
        shadow_text(base, (W // 2, 168 + i * 38), ln, fc, fill=(235, 235, 235))
    fn = Mixed(FONT_ARM, 34)
    shadow_text(base, (W - 70, 112), f"{n}/{total}", fn, anchor="ra")
    return base.convert("RGB")


def build(name):
    slides = CAROUSELS[name]
    od = OUT / name
    od.mkdir(parents=True, exist_ok=True)
    for i, (src, text, credit, focus) in enumerate(slides, 1):
        slide(src, text, credit, focus, i, len(slides)).save(od / f"{i:02d}.jpg", quality=92)
    cap, auth, tags = CAPTIONS[name]
    (od / "caption.txt").write_text(f"{cap}\n\n{auth}\n\n{tags}\n", encoding="utf-8")
    print(name, len(slides), "слайдов →", od)


if __name__ == "__main__":
    for nm in (sys.argv[1:] or CAROUSELS):
        build(nm)
