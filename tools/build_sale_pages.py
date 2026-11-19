#!/usr/bin/env python3
"""Лавка музея (19.11.2026, концепт A «Бумажный стол»; была витрина v2 14.11 и С1 11.11): /shop, /buy /t /i /f, /w, /pay, /thanks — ВСЕ из одного шаблона.

  python3 tools/build_sale_pages.py                      # собрать shop/ buy/ t/ i/ f/ w/ pay/ thanks/ (index.html) + assets/spots/spots.json + ссылка «Лавка музея» в index.html
  python3 tools/build_sale_pages.py --check              # ничего не писать: файлы на диске == шаблон? (код выхода 1, если нет)
  python3 tools/build_sale_pages.py --hy-lines FILE      # выгрузить армянские строки на вычитку (hy | ru)
  python3 tools/build_sale_pages.py --import-spots work/money/spots   # один раз: картинки assets/spots/ из мест (нужны cv2, PIL)
  python3 tools/build_sale_pages.py --import-shop        # один раз: картинки обоев assets/shop/ из пака work/wallpapers/pack-01 и content/products/wallpapers-01
  python3 tools/build_sale_pages.py --out DIR --demo-sold B1          # пробная сборка в DIR (снимки), building.json не трогается

Страницы:
  /shop  — лавка: стол музея, вещи отпечатками на паспарту с бумажной биркой (надпись $15, обои $3, «скоро»). Ссылка с главной — маленькая
           «Лавка музея» в шапке (build_pages.shop_link, метки <!-- shop-link -->; этот сборщик вписывает её в index.html).
  /buy, /t, /i, /f — страница НАДПИСИ, ОДИН экран: пример художника для выбранного места → полароиды 8 мест → имя → кнопка → /pay → Polar.
           Одна и та же страница, отличается только src кнопки (канал): старые ссылки из постов (/i, /buy, /t, /f) открывают новую страницу.
           Пример: у мест B1 (имя) и C1 (пара) — свой настоящий пример художника; у остальных — пример ближайшего похожего места
           с честной подписью «пример художника · с места № N» и вырезкой самого места рядом (EX_FOR). Текст поверх рисунка кодом не рисуем.
  /w     — обои «Потерянный Ереван»: 16 превью из пака, кнопка → /pay/?item=w → касса обоев Polar.
  /pay   — 1 с на счётчик Cloudflare → касса Polar: надпись — utm_source, reference_id, custom_field_data.spot / .inscription
           (поля кабинета Polar со слагами spot и inscription); обои (item=w) — своя касса, utm_source.
  /thanks — после оплаты (Success URL обеих касс — /thanks/): текст надписи или обоев — по ?item=w или по последнему выбору (localStorage).
Места: assets/spots/spots.json (публичный список, без личных данных) — координаты, вырезки, max_len (длина имени; у «пары» — 1 буква), «продано». Продано = места, записанные в
tests/pogos-petros/building.json → inscriptions (поле spot или note «место B1» — так пишут deliver_inscription и stanok insert --spot).
Число проданных обязано совпасть с sale.total − sale.left, иначе стоп (рассинхрон — чинить building.json, не порог).
После каждой продажи — эта же команда и publish_hub. Статистика Cloudflare — build_pages.analytics_snippet() (как в С1).
Код движка и зданий не трогает."""
import argparse
import hashlib
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_pages as bp   # noqa: E402  analytics_snippet, hub_with_shop_link

BUILDING = ROOT / 'tests' / 'pogos-petros' / 'building.json'
POLAR_URL = 'https://buy.polar.sh/polar_cl_Kg0IsBOzBPrUe7rbPfv96KEalw8XRtfawRUrQ4UsmuJ'   # касса «надпись на Погос-Петросе» (Polar, org Chka)
POLAR_WALL = 'https://buy.polar.sh/polar_cl_MBl8f5Gi4RpMoHJj4ips7qDm17QZKXGdkYrWZ1ZjOir'  # касса «Chka — Wallpapers 01: Lost Yerevan», $3 (19.11)
POLAR_FIELDS = ('spot', 'inscription')   # слаги полей кабинета Polar (Settings → Custom Fields, Text) — custom_field_data.<слаг>
PRICE_USD = 15
WALL_USD = 3
DAYS = 7
SHARE_URL = 'https://chka.am/shop'
CHANNELS = {'buy': 'site', 't': 'tiktok', 'i': 'instagram', 'f': 'facebook'}   # папка страницы надписи -> src кнопки
PAY_CHANNELS = ['site', 'tiktok', 'instagram', 'facebook']                   # допустимые src на /pay (остальное -> site)
PAGES = ['shop', 'buy', 't', 'i', 'f', 'w', 'pay', 'thanks']
TYPES = ('name', 'couple')
NAME_MAX_LIMIT = 12   # верхняя граница max_len имени в spots.json
# длина имени на месте (пишет --import-spots; потом правда — в spots.json): стены 10, мелкие места 6; «пара» — по одной букве
SPOT_MAX = {'A1': 10, 'A2': 6, 'B1': 10, 'B2': 10, 'C1': 1, 'C2': 6, 'F1': 1, 'F2': 10}
SPOTS_DIR = 'assets/spots'
SPOTS_JSON = SPOTS_DIR + '/spots.json'
SHOP_DIR = 'assets/shop'
VIEW_Y0 = 1050                # окно кадра (для --import-spots): высокий кадр 1536×2731, y от 1050 до низа (места — в нижней трети)
FRAME_W = 1000                # ширина картинки кадра
CROP_W = 480                  # вырезка места (превью надписи), webp ≤ 40 КБ
# доля ширины вырезки без чёрной каймы справа (место у края кадра: A2, F2); остальные вырезки — на всю ширину. Если пересобрать вырезки (--import-spots) — перемерить.
CROP_VW = {'A2': 0.667, 'F2': 0.869}
EX_NAME, EX_COUPLE = 'ex-b1-1.webp', 'ex-c1-1.webp'   # настоящие примеры художника (имя на камне — место B1, сердце и 2 буквы на дереве — место C1)
EX_OWN = {'name': 'B1', 'couple': 'C1'}               # чей это пример: у этих мест он «свой», у остальных — «с места № N» (честная подпись)
EXAMPLES = [('ex-b1-0.webp', 'B1_crop.png', None), ('ex-b1-1.webp', 'B1_crop.png', 'B1_NAREK_gemini.jpeg'), ('ex-c1-1.webp', 'C1_crop.png', 'C1_AL_gemini.jpeg')]
OG = 'og.jpg'
SNIP = re.compile(r'<!--chka-analytics-->(.*?)<!--/chka-analytics-->', re.S)
SOLD_NOTE = re.compile(r'место\s+([A-Z][0-9])\b')
LANGS = ('hy', 'ru', 'en')

# обои (пак work/wallpapers/pack-01, 16 рисунков; в лавке — уменьшенные копии, --import-shop)
WALL_N = 16
WALL_FAN_SHOP = (7, 1, 12)     # лавка: ночь, день, снег
WALL_FAN_W = (9, 0, 13)        # /w: ночь, ЭКРАН БЛОКИРОВКИ (0 = content/products/wallpapers-01/02-lockscreen-day.jpg), снег
WALL_PACK = 'work/wallpapers/pack-01/chka-wallpapers-01/iPhone_1290x2796'
WALL_LOCK_SRC = 'content/products/wallpapers-01/02-lockscreen-day.jpg'
WALL_LOCK_BOX = (172, 217, 909, 1869)   # телефон на превью (рамка) — вырезаем без подписей
WALL_OG = 'og-w.jpg'

# кадры: id -> (hy, ru, en) (проверка spots.json; «где» в старых выборах)
FRAMES = {
    'A': ('Եկեղեցու բակը', 'Двор церкви', 'The churchyard'),
    'B': ('Եկեղեցու պատը', 'Стена церкви', 'The church wall'),
    'C': ('Ծառը փողոցում', 'Дерево на улице', 'The tree in the street'),
    'F': ('Շատրվանը', 'Фонтан', 'The fountain'),
}
SPOT_FRAME = {'A1': 'A', 'A2': 'A', 'B1': 'B', 'B2': 'B', 'C1': 'C', 'C2': 'C', 'F1': 'F', 'F2': 'F'}
WHERE = {k: FRAMES[v] for k, v in SPOT_FRAME.items()}
# название места на бирке (макет A); hy не вычитан носителем
SPOT_NAME = {
    'A1': ('Հին պատը մուտքի մոտ', 'Старая стена у входа', 'Old wall by the entrance'),
    'A2': ('Պատի եզրը ծառի մոտ', 'Край стены у дерева', 'End of the wall by the tree'),
    'B1': ('Ցածր պատը ճանապարհի մոտ', 'Низкая стена у дороги', 'Low wall by the road'),
    'B2': ('Երկար պատը եկեղեցու մոտ', 'Длинная стена у церкви', 'Long wall by the church'),
    'C1': ('Ծառը առվի մոտ', 'Дерево у арыка', 'Tree by the canal'),
    'C2': ('Կամրջակը առվի վրա', 'Мостик над арыком', 'Little bridge over the canal'),
    'F1': ('Շատրվանի եզրը', 'Край фонтана', 'Edge of the fountain'),
    'F2': ('Սալը շատրվանի մոտ', 'Плита у фонтана', 'Slab by the fountain'),
}
SPOT_MAT = {'C1': 'wood'}   # остальные — камень

# (hy, ru, en). {…} подставляются шаблоном. Обращение на «ты», как в вычитанной витрине v2 и на главной («Թողնել քո անունը»). На вычитку — --hy-lines.
STR = {
    'shop':      ('Թանգարանի խանութ', 'Лавка музея', 'Museum shop'),
    'shop_k':    ('Խանութի կատալոգ · աշուն 2026', 'Каталог лавки · осень 2026', 'Shop catalogue · autumn 2026'),
    'shop_sub':  ('Այստեղից ամեն իր օգնում է նկարել հաջորդ շենքը։', 'Каждая вещь отсюда помогает нарисовать следующее здание.', 'Everything here helps us draw the next building.'),
    'desc_shop': ('Գրություն Պողոս-Պետրոսի նկարում և հին Երևանի պաստառներ։ «Չկա» թանգարանի խանութ։',
                  'Надпись в рисунке Погос-Петроса и обои старого Еревана. Лавка музея «Չկա».',
                  'A name in the drawing of Poghos-Petros and wallpapers of old Yerevan. The Չկա museum shop.'),
    'insc':      ('Գրություն քարի վրա', 'Надпись в камне', 'Your name in stone'),
    'insc_d':    ('Քո անունը՝ ընդմիշտ Պողոս-Պետրոսի նկարում', 'Твоё имя — навсегда в рисунке Погос-Петроса', 'Your name, forever in the drawing of Poghos-Petros'),
    'insc_meta': ('{total} տեղ · ազատ՝ {left}', '{total} мест · свободно {left}', '{total} spots · {left} free'),
    'desc':      ('Նկարիչը քո անունը կփորագրի քանդված եկեղեցու նկարում՝ քարի վրա։ $15, մինչև 7 օր։',
                  'Художник вырежет твоё имя на камне в рисунке снесённой церкви. $15, до 7 дней.',
                  'An artist carves your name into a stone in the drawing of a demolished church. $15, within 7 days.'),
    'wp':        ('Պաստառներ «Կորած Երևանը»', 'Обои «Потерянный Ереван»', 'Wallpapers “Lost Yerevan”'),
    'wp_d':      ('16 նկար հեռախոսի համար՝ ցերեկ, գիշեր, ձյուն', '16 рисунков для телефона: день, ночь, снег', '16 drawings for your phone: day, night, snow'),
    'desc_w':    ('16 ձեռքով նկարված պաստառ Երևանի շենքերով, որոնք այլևս չկան։ iPhone և Android։',
                  '16 нарисованных вручную обоев со зданиями Еревана, которых больше нет. iPhone и Android.',
                  '16 hand-drawn phone wallpapers of Yerevan buildings that are gone. iPhone and Android.'),
    'soon_h':    ('Շուտով խանութում', 'Скоро в лавке', 'Coming to the shop'),
    'soon':      ('Շուտով', 'Скоро', 'Soon'),
    's_nik':     ('Գրություններ Սուրբ Նիկողայոսում', 'Надписи в Никольском соборе', 'Names in St. Nicholas Cathedral'),
    's_post':    ('Բացիկներ', 'Открытки', 'Postcards'),
    'money':     ('Խանութի գումարը գնում է նոր շենքերի նկարներին։', 'Деньги лавки идут на рисунки новых зданий.', 'Shop money goes into drawing new buildings.'),
    'back':      ('Խանութ', 'Лавка', 'Shop'),
    'hall1':     ('Սրահ I · Պողոս-Պետրոս', 'Зал I · Погос-Петрос', 'Room I · Poghos-Petros'),
    'hall2':     ('Սրահ II · Երևանը հեռախոսում', 'Зал II · Ереван в телефоне', 'Room II · Yerevan on your phone'),
    'place':     ('Ընտրիր տեղը', 'Выбери место', 'Choose a spot'),
    'free':      ('ազատ՝ {left} / {total}', 'свободно {left} из {total}', '{left} of {total} free'),
    'none_free': ('Բոլոր տեղերը վաճառված են', 'Все места проданы', 'All spots are sold'),
    'no':        ('տեղ № {n}', '№ {n}', 'No. {n}'),
    'sold':      ('Վաճառված', 'Продано', 'Sold'),
    'name':      ('Քո անունը', 'Твоё имя', 'Your name'),
    'letters':   ('Երկու տառ', 'Две буквы', 'Two letters'),
    'lim':       ('մինչև {n} տառ', 'до {n} букв', 'up to {n} letters'),
    'lim_two':   ('մեկական տառ', 'по одной букве', 'one letter each'),
    'hint_couple': ('Յուրաքանչյուր դաշտում՝ մեկ տառ', 'В каждом поле — одна буква', 'One letter in each box'),
    'bad':       ('Միայն տառեր', 'Только буквы', 'Letters only'),
    'need':      ('Գրիր անունը', 'Напиши имя', 'Write the name'),
    'need_two':  ('Գրիր երկու տառ', 'Напиши две буквы', 'Write two letters'),
    'ex_own':    ('նկարչի օրինակ', 'пример художника', 'artist’s example'),
    'ex_from':   ('նկարչի օրինակ · № {n} տեղից', 'пример художника · с места № {n}', 'artist’s example · from spot No. {n}'),
    'your_spot': ('քո տեղը', 'твоё место', 'your spot'),
    'your':      ('Քո գրությունը', 'Твоя надпись', 'Your inscription'),
    'days':      ('պատրաստ՝ {n} օրում', 'готово за {n} дней', 'ready in {n} days'),
    'stone':     ('քար', 'камень', 'stone'),
    'wood':      ('ծառ', 'дерево', 'tree'),
    'cta':       ('Թողնել անունը · $15', 'Оставить надпись · $15', 'Leave your name · $15'),
    'cta_note':  ('Վճարում քարտով՝ Polar-ի միջոցով։ Նկարիչը կփորագրի մինչև 7 օրում, հղումը կգա էլ. փոստով։ Եթե դուր չգա՝ անվճար կվերանկարենք։',
                  'Оплата картой через Polar. Художник вырежет надпись до 7 дней, ссылка придёт на почту. Если не понравится — переделаем бесплатно.',
                  "Card payment via Polar. The artist carves it within 7 days, the link arrives by email. If you don't like it — we'll redo it for free."),
    'wp_l1':     ('16 նկար՝ առանց գրությունների և նշանների', '16 рисунков, без надписей и знаков', '16 drawings, no text or watermarks'),
    'wp_l2':     ('ժամացույցը չի ծածկում շենքը', 'часы не закрывают здание', 'the clock never covers the building'),
    'wp_l3':     ('iPhone 1290×2796 և Android 1440×3200', 'iPhone 1290×2796 и Android 1440×3200', 'iPhone 1290×2796 and Android 1440×3200'),
    'wp_l4':     ('քո հեռախոսի համար, ոչ վաճառքի', 'для своего телефона, не для продажи', 'for your own phone, not for resale'),
    'wp_tap':    ('Սեղմիր նկարին՝ տեսնելու համար', 'Нажми на рисунок, чтобы рассмотреть', 'Tap a drawing to see it'),
    'buy_w':     ('Գնել · $3', 'Купить · $3', 'Buy · $3'),
    'buy_w_note': ('Վճարում քարտով՝ Polar-ի միջոցով։ Ներբեռնման հղումը՝ անմիջապես վճարումից հետո։',
                   'Оплата картой через Polar. Ссылка на скачивание — сразу после оплаты.',
                   'Card payment via Polar. The download link comes right after payment.'),
    'foot':      ('Երևանի քանդված շենքերի թանգարան', 'Музей снесённых зданий Еревана', "Museum of Yerevan's demolished buildings"),
    'pay_open':  ('Բացվում է վճարման էջը…', 'Открываем оплату…', 'Opening checkout…'),
    'pay_hand':  ('Չբացվե՞ց։ Սեղմիր այստեղ։', 'Не открылось — нажми сюда.', "Didn't open? Tap here."),
    'th_h':      ('Շնորհակալություն', 'Спасибо', 'Thank you'),
    'th_p':      ('Գրությունը պատրաստ կլինի մինչև {date}։ Հղումը կուղարկենք էլ. փոստով։',
                  'Надпись будет готова до {date}. Ссылка придёт письмом.',
                  'Your inscription will be ready by {date}. The link will arrive by email.'),
    'th_sel':    ('Քո ընտրությունը՝', 'Твой выбор:', 'Your choice:'),
    'th_w':      ('Պաստառները քոնն են։ Ներբեռնման հղումը կգա Polar-ի նամակով։ Չկա՞՝ նայիր «Սպամ»-ում։',
                  'Обои твои. Ссылка на скачивание придёт письмом от Polar. Нет письма — загляни в «Спам».',
                  "The wallpapers are yours. The download link arrives in an email from Polar. No email? Check your spam."),
    'th_back':   ('Վերադառնալ խանութ', 'Вернуться в лавку', 'Back to the shop'),
    'share':     ('Ցույց տալ ընկերներին', 'Показать друзьям', 'Show your friends'),
    'copied':    ('Պատճենվեց', 'Скопировано', 'Copied'),
    'share_t':   ('«Չկա» թանգարանի խանութ', 'Лавка музея «Չկա»', 'The Չկա museum shop'),
    'share_x':   ('Չկա — Երևանի քանդված շենքերի թանգարան', 'Չկա — музей снесённых зданий Еревана', "Չկա — museum of Yerevan's demolished buildings"),
    'alt_ba':    ('Նկար՝ ցածր պատի վրա փորագրված NAREK անունը', 'Рисунок: низкая стена с вырезанным именем NAREK', 'Drawing: a low wall with the name NAREK carved in it'),
    'alt_pair':  ('Նկար՝ ծառի բնին փորագրված սիրտ և A + L տառերը', 'Рисунок: сердце и буквы A + L на стволе дерева', 'Drawing: a heart and the letters A + L carved on a tree trunk'),
    'alt_w':     ('Պաստառ՝ հին Երևանի նկար', 'Обои: рисунок старого Еревана', 'Wallpaper: a drawing of old Yerevan'),
    'alt_lock':  ('Պաստառը հեռախոսի կողպված էկրանին', 'Обои на экране блокировки телефона', 'The wallpaper on a phone lock screen'),
    'ph_name':   ('ԱՆԻ', 'АНЯ', 'ANI'),
}


def esc(s):
    return html.escape(s, quote=True)


def tr(key, subs=None, table=None):
    """Три <span lang> с текстом; subs — {плейсхолдер: готовый HTML}. table — свой (hy, ru, en) вместо STR[key]."""
    vals = table if table is not None else STR[key]
    out = []
    for i, l in enumerate(LANGS):
        t = esc(vals[i])
        for k, v in (subs or {}).items():
            t = t.replace('{%s}' % k, v)
        out.append('<span class="i18n-inline" lang="%s">%s</span>' % (l, t))
    return ''.join(out)


def plain(key, lang):
    return STR[key][LANGS.index(lang)]


def asset_v(rel, root=ROOT):
    return hashlib.sha1((root / rel).read_bytes()).hexdigest()[:8]


def wall_name(i, size):
    return '%s/wp-%02d%s.webp' % (SHOP_DIR, i, '-s' if size == 's' else '')


def shop_files():
    """Картинки лавки (--import-shop): 16 обоев ×2 размера, экран блокировки, og обоев."""
    return [wall_name(i, s) for i in range(1, WALL_N + 1) for s in ('s', 'm')] + ['%s/wp-lock.webp' % SHOP_DIR, '%s/%s' % (SHOP_DIR, WALL_OG)]


def spot_files():
    return ['%s/frame-%s.webp' % (SPOTS_DIR, f.lower()) for f in FRAMES] + ['%s/%s.webp' % (SPOTS_DIR, s) for s in WHERE] + \
        ['%s/%s' % (SPOTS_DIR, n) for n, _, _ in EXAMPLES] + ['%s/%s' % (SPOTS_DIR, OG)]


ASSETS = ['assets/sale.css', 'assets/sale.js', 'assets/paper.webp', 'assets/sale-ex-1.webp', SPOTS_JSON] + spot_files() + shop_files()


def sale_block(path=BUILDING):
    """sale из building.json: total, left (целые, 0 <= left <= total); иначе стоп с понятным текстом."""
    s = json.loads(Path(path).read_text(encoding='utf-8')).get('sale')
    if not isinstance(s, dict):
        raise SystemExit('СТОП: в %s нет блока sale' % path)
    t, l = s.get('total'), s.get('left')
    if not (isinstance(t, int) and isinstance(l, int) and not isinstance(t, bool) and not isinstance(l, bool) and 0 < t and 0 <= l <= t):
        raise SystemExit('СТОП: sale.total/left в %s должны быть целыми, 0 <= left <= total (сейчас %r / %r)' % (path, t, l))
    return {'total': t, 'left': l}


def sold_from_building(path=BUILDING):
    """Проданные места — из inscriptions building.json: поле spot или note «место B1» (deliver_inscription, stanok insert --spot)."""
    b = json.loads(Path(path).read_text(encoding='utf-8'))
    out = []
    for x in b.get('inscriptions') or []:
        sp = x.get('spot')
        if not sp:
            m = SOLD_NOTE.search(str(x.get('note', '')))
            sp = m.group(1) if m else None
        if sp:
            out.append(sp)
        else:
            raise SystemExit('СТОП: в %s надпись %r без места (нет spot / note «место XX») — витрина не знает, какое место продано' % (path, x.get('id')))
    return out


def load_spots(root=ROOT):
    """assets/spots/spots.json — геометрия мест (пишет --import-spots); проверка: те же места и кадры, что в WHERE / FRAMES."""
    f = root / SPOTS_JSON
    if not f.is_file():
        raise SystemExit('СТОП: нет %s — python3 tools/build_sale_pages.py --import-spots work/money/spots' % SPOTS_JSON)
    d = json.loads(f.read_text(encoding='utf-8'))
    ids = [s['id'] for s in d.get('spots', [])]
    frs = [x['id'] for x in d.get('frames', [])]
    if ids != list(WHERE) or frs != list(FRAMES):
        raise SystemExit('СТОП: %s: места %s / кадры %s не совпадают с WHERE / FRAMES в сборщике' % (SPOTS_JSON, ids, frs))
    for s in d['spots']:
        if s['frame'] not in FRAMES or s['type'] not in TYPES or not (0 <= s['x'] <= 100 and 0 <= s['y'] <= 100):
            raise SystemExit('СТОП: %s: плохое место %r' % (SPOTS_JSON, s))
        m = s.get('max_len')
        if not (isinstance(m, int) and not isinstance(m, bool) and (m == 1 if s['type'] == 'couple' else 1 <= m <= NAME_MAX_LIMIT)):
            raise SystemExit('СТОП: %s: место %s: max_len %r — у имени 1…%d, у пары ровно 1 (по букве в каждом поле)' % (SPOTS_JSON, s['id'], m, NAME_MAX_LIMIT))
    return d


def check_sold(sale, sold, spots):
    sold = list(sold)
    ids = [s['id'] for s in spots['spots']]
    bad = [x for x in sold if x not in ids]
    if bad:
        raise SystemExit('СТОП: продано неизвестное место %s (места: %s)' % (', '.join(bad), ', '.join(ids)))
    if len(set(sold)) != len(sold):
        raise SystemExit('СТОП: одно место продано дважды: %s' % ', '.join(sorted(sold)))
    if sale['total'] != len(ids):
        raise SystemExit('СТОП: sale.total = %d, а мест на витрине %d' % (sale['total'], len(ids)))
    if len(sold) != sale['total'] - sale['left']:
        raise SystemExit('СТОП: рассинхрон — по inscriptions продано %d (%s), а sale.total − sale.left = %d' % (
            len(sold), ', '.join(sold) or '—', sale['total'] - sale['left']))
    return set(sold)


def public_json(spots, sold):
    """Публичный список мест: геометрия + sold. Без текстов надписей и личных данных."""
    d = {'note': 'Места надписей chka.am (Погос-Петрос). Собирает tools/build_sale_pages.py; sold — из building.json. Без личных данных.',
         'building': 'pogos-petros', 'price_usd': PRICE_USD, 'days': DAYS,
         'frames': spots['frames'],
         'spots': [dict({k: v for k, v in s.items() if k != 'sold'}, sold=s['id'] in sold) for s in spots['spots']]}
    return json.dumps(d, ensure_ascii=False, indent=1) + '\n'


def analytics(root=ROOT):
    """Сниппет Cloudflare: tools/analytics.json, а нет его — из уже собранной buy/index.html. Нет нигде — стоп."""
    snip = bp.analytics_snippet()
    if snip:
        return snip
    f = root / 'buy' / 'index.html'
    if f.is_file():
        m = SNIP.search(f.read_text(encoding='utf-8'))
        if m and m.group(1).strip():
            return m.group(1)
    raise SystemExit('СТОП: нет токена статистики (tools/analytics.json {"cloudflare_token": "32 hex"}) и в buy/index.html нет сниппета — страницы без счётчика не пишем')


def head(title, desc, snippet, v, robots=True, og_img='%s/%s' % (SPOTS_DIR, OG), url=SHARE_URL):
    og = ('<meta property="og:type" content="website"><meta property="og:title" content="%s"><meta property="og:description" content="%s">'
          '<meta property="og:image" content="https://chka.am/%s"><meta property="og:url" content="%s">') % (esc(title), esc(desc), og_img, url)
    return (
        '<!DOCTYPE html>\n<html lang="hy" data-lang="hy">\n<head>\n<meta charset="utf-8">\n'
        '<script>(function(){var d=document.documentElement,l="hy",q=(location.search.match(/[?&]lang=(hy|ru|en)/)||[])[1];'
        'try{l=q||localStorage.getItem("chka-lang")||"hy"}catch(e){l=q||"hy"}'
        'if(["hy","ru","en"].indexOf(l)<0)l="hy";d.setAttribute("data-lang",l);d.setAttribute("lang",l);d.className+=" js"})();</script>\n'
        '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">\n'
        '<title>%s</title>\n<meta name="description" content="%s">\n<meta name="theme-color" content="#ebdfc4">\n%s\n'
        '<link rel="icon" href="../assets/favicon-32.png">\n<link rel="apple-touch-icon" href="../assets/icon-180.png">\n'
        '<link rel="stylesheet" href="../assets/sale.css?v=%s">\n'
        '<!--chka-analytics-->%s<!--/chka-analytics--></head>\n'
    ) % (esc(title), esc(desc), ('<meta name="robots" content="noindex">' if robots else '') + og, v['css'], snippet)


ICO_BACK = '<svg class="ico" viewBox="0 0 24 24" aria-hidden="true"><path d="M15 5l-7 7 7 7"/></svg>'
ICO_PEN = '<svg class="ico pen" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 20l4-1 11-11-3-3L5 16z"/><path d="M14 7l3 3"/></svg>'
ICO_LEAF = '<svg class="ico" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 20c4-1 7-4 9-8l3-6 2 2-6 3c-4 2-7 5-8 9z"/></svg>'
LANG_LABEL = {'hy': 'Հայ', 'ru': 'Рус', 'en': 'Eng'}


def stamp_svg():
    """Штамп «продано» — как почтовый штемпель главной: hy сверху по дуге, ru снизу, en в середине."""
    return ('<svg class="stamp" viewBox="0 0 120 120" aria-hidden="true"><circle cx="60" cy="60" r="54" fill="#fbf6ea" fill-opacity=".72"/>'
            '<g fill="none" stroke="currentColor" stroke-linecap="round"><circle cx="60" cy="60" r="54" stroke-width="3"/>'
            '<circle cx="60" cy="60" r="47" stroke-width="1.2"/><path d="M20 48h80M20 72h80" stroke-width="1.6"/></g>'
            '<path id="st-top" d="M22 60a38 38 0 0 1 76 0" fill="none"/><path id="st-bot" d="M14 60a46 46 0 0 0 92 0" fill="none"/>'
            '<g fill="currentColor" font-family="Chka Serif, Georgia, serif" font-weight="700">'
            '<text font-size="12.5" letter-spacing="1.2"><textPath href="#st-top" startOffset="50%" text-anchor="middle">ՎԱՃԱՌՎԱԾ</textPath></text>'
            '<text font-size="11.5" letter-spacing="1.6"><textPath href="#st-bot" startOffset="50%" text-anchor="middle">ПРОДАНО</textPath></text>'
            '<text x="60" y="67" text-anchor="middle" font-size="19" letter-spacing="2">SOLD</text></g></svg>')


def lang_switch():
    return '<div class="langs" role="group" aria-label="Language">%s</div>' % ''.join(
        '<button type="button" data-set-lang="%s" aria-pressed="%s" lang="%s">%s</button>' % (l, 'true' if l == 'hy' else 'false', l, LANG_LABEL[l]) for l in LANGS)


def top(back=True):
    """Шапка: на лавке — логотип (на главную), на страницах товаров — «‹ Лавка»; справа — язык."""
    left = ('<a class="back" href="/shop/">%s<span>%s</span></a>' % (ICO_BACK, tr('back')) if back else
            '<a class="logo" href="/" aria-label="chka.am"><span>Չկա</span><i aria-hidden="true"></i></a>')
    return '<header class="top">%s%s</header>\n' % (left, lang_switch())


def foot():
    return '<footer class="sfoot"><a class="sfoot-mark" href="/" aria-label="chka.am">Չկա</a><span>%s</span></footer>\n' % tr('foot')


def script(v):
    return '<script src="../assets/sale.js?v=%s" defer></script>\n</body>\n</html>\n' % v['js']


def tag(inner, cls=''):
    """Бумажная бирка на нитке (как кнопка B на главной)."""
    return '<span class="tag%s">%s</span>' % (cls, inner)


def img(src, w, h, alt='', lazy=False, cls=''):
    return '<img%s src="../%s" width="%d" height="%d" alt="%s" decoding="async"%s>' % (
        (' class="%s"' % cls) if cls else '', src, w, h, esc(alt), ' loading="lazy"' if lazy else '')


# ---------------- /shop ----------------
def page_shop(sale, snippet, v):
    left, total = sale['left'], sale['total']
    insc = ('<a class="item insc" href="/buy/">'
            '<span class="print">%s</span>%s<span class="cap">%s</span></a>') % (
        img('assets/sale-ex-1.webp', 640, 640, plain('alt_ba', 'hy')),
        tag('<b>%s</b><small><span class="pr">$%d</span> · %s</small>' % (tr('insc'), PRICE_USD, tr('insc_meta', {'total': str(total), 'left': str(left)}))),
        tr('insc_d'))
    fan = ''.join('<span class="print p%d">%s</span>' % (k + 1, img(wall_name(i, 'm'), 480, 1040, plain('alt_w', 'hy'))) for k, i in enumerate(WALL_FAN_SHOP))
    wall = ('<a class="item wp" href="/w/"><span class="fan">%s%s</span><span class="cap">%s</span></a>') % (
        fan, tag('<b>%s</b><small><span class="pr">$%d</span> · 16 · iPhone · Android</small>' % (tr('wp'), WALL_USD)), tr('wp_d'))
    soon = ('<div class="soonbox"><p class="kicker">%s</p><div class="soon">%s</div></div>') % (
        tr('soon_h'), ''.join('<div class="env"><span class="kicker">%s</span><b>%s</b></div>' % (tr('soon'), tr(k)) for k in ('s_nik', 's_post')))
    body = ('<body data-page="store">\n<div class="wrap">\n%s<main>\n<div class="shop-h"><div><p class="kicker">%s</p><h1>%s</h1></div><p class="sub">%s</p></div>\n'
            '<div class="items">%s%s%s</div>\n<p class="money">%s<span>%s</span></p>\n</main>\n%s</div>\n') % (
        top(back=False), tr('shop_k'), tr('shop'), tr('shop_sub'), insc, wall, soon, ICO_LEAF, tr('money'), foot())
    return head('Չկա · %s' % plain('shop', 'hy'), plain('desc_shop', 'hy'), snippet, v, robots=False, url=SHARE_URL) + body + script(v)


# ---------------- /buy /t /i /f: надпись на одном экране ----------------
def ex_for(spot):
    """Какой настоящий пример показать месту: свой (B1, C1) или ближайшего похожего места того же типа. -> (файл, id места примера)."""
    own = EX_OWN[spot['type']]
    return (EX_NAME if spot['type'] == 'name' else EX_COUPLE), own


def page_insc(folder, sale, snippet, v, spots, sold):
    src = CHANNELS[folder]
    ids = [s['id'] for s in spots['spots']]
    num = {sid: i + 1 for i, sid in enumerate(ids)}
    free = [s for s in spots['spots'] if s['id'] not in sold]
    first = next((s for s in free if s['id'] == EX_OWN['name']), free[0] if free else spots['spots'][0])
    ex_file, ex_id = ex_for(first)
    vw = CROP_VW.get(first['id'], 1)
    lim0 = tr('lim_two') if first['type'] == 'couple' else tr('lim', {'n': str(first['max_len'])})
    pols, names = [], []
    for s in spots['spots']:
        sid, is_sold = s['id'], s['id'] in sold
        ef, eid = ex_for(s)
        aria = '%s · %s%s' % (plain('no', 'hy').replace('{n}', str(num[sid])), SPOT_NAME[sid][0], (' · ' + plain('sold', 'hy')) if is_sold else '')
        pols.append(
            '<button type="button" class="spot%s pol" data-spot="%s" data-type="%s" data-max="%d" data-n="%d" data-ex="%s" data-exn="%d" data-mat="%s"%s aria-pressed="%s" aria-label="%s"%s>'
            '<span class="pic"><img src="../%s/%s.webp" width="%d" height="%d" alt="" loading="lazy" decoding="async"></span><span class="no">%s</span>%s</button>' % (
                ' sold' if is_sold else '', sid, s['type'], s['max_len'], num[sid], ef, num[eid], SPOT_MAT.get(sid, 'stone'),
                (' style="--vw:%s"' % CROP_VW[sid]) if sid in CROP_VW else '', 'true' if s is first and not is_sold else 'false', esc(aria),
                ' disabled' if is_sold else '', SPOTS_DIR, sid, CROP_W, CROP_W, tr('no', {'n': str(num[sid])}), stamp_svg() if is_sold else ''))
        names.append('<span data-name="%s">%s</span>' % (sid, tr(None, table=SPOT_NAME[sid])))
    left, total = len(free), len(ids)
    exmark = ('<span class="exmark"><span class="ex-own"%s>%s</span><span class="ex-from"%s>%s</span></span>') % (
        '' if first['id'] == ex_id else ' hidden', tr('ex_own'), ' hidden' if first['id'] == ex_id else '', tr('ex_from', {'n': '<b class="exn">%d</b>' % num[ex_id]}))
    mine = ('<span class="mine"%s><span class="pic" style="--vw:%s"><img class="mine-img" src="../%s/%s.webp" width="%d" height="%d" alt="" decoding="async"></span><small>%s</small></span>') % (
        '' if first['id'] != ex_id else ' hidden', vw, SPOTS_DIR, first['id'], CROP_W, CROP_W, tr('your_spot'))
    tg = tag('<small class="t-your" hidden>%s</small><b class="t-n">%s</b><i class="t-yours" hidden></i><small class="t-meta"><span class="t-lim">%s</span> · %s</small>' % (
        tr('your'), tr(None, table=SPOT_NAME[first['id']]), lim0, tr('days', {'n': str(DAYS)})), ' t-stage')
    stage = ('<div class="col-pic"><p class="kicker">%s</p><h1>%s</h1>'
             '<div class="stage"><span class="print"><img class="ex-img" src="../%s/%s" width="640" height="640" alt="%s" decoding="async" fetchpriority="high"></span>%s%s%s</div></div>') % (
        tr('hall1'), tr('insc'), SPOTS_DIR, ex_file, esc(plain('alt_ba' if first['type'] == 'name' else 'alt_pair', 'hy')), exmark, mine, tg)
    name_one = ('<div class="namebox g-name"%s>%s<input id="n1" name="n1" type="text" maxlength="%d" autocomplete="off" autocapitalize="characters" spellcheck="false" '
                'enterkeyhint="go" aria-labelledby="nl"><small class="cnt" aria-hidden="true"></small></div>') % (
        ' hidden' if first['type'] == 'couple' else '', ICO_PEN, first['max_len'] if first['type'] == 'name' else NAME_MAX_LIMIT)
    name_two = ('<div class="namebox g-couple"%s>%s<input id="na" name="na" type="text" maxlength="2" autocomplete="off" autocapitalize="characters" spellcheck="false" '
                'enterkeyhint="next" aria-labelledby="nl" aria-describedby="hc"><span class="plus" aria-hidden="true">+</span>'
                '<input id="nb" name="nb" type="text" maxlength="2" autocomplete="off" autocapitalize="characters" spellcheck="false" enterkeyhint="go" aria-labelledby="nl" aria-describedby="hc">'
                '<small id="hc" class="hc">%s</small></div>') % (' hidden' if first['type'] != 'couple' else '', ICO_PEN, tr('hint_couple'))
    ph = ' '.join('data-ph-%s="%s"' % (l, esc(plain('ph_name', l))) for l in LANGS)
    side = ('<div class="col-side">'
            '<div class="lbl"><span>%s</span><small class="free">%s</small></div>'
            '<div class="strip" role="group" aria-label="%s">%s</div>'
            '<form class="names" novalidate %s>'
            '<div class="lbl"><span id="nl"><span class="l-name"%s>%s</span><span class="l-two"%s>%s</span></span><small class="lim">%s</small></div>%s%s'
            '<p class="bad" hidden>%s</p><p class="need" hidden><span class="nd-name">%s</span><span class="nd-two" hidden>%s</span></p></form>'
            '<div class="cta"><a class="btn" href="/pay/?src=%s">%s</a><p class="note">%s</p></div></div>') % (
        tr('place'), tr('free', {'left': str(left), 'total': str(total)}) if left else tr('none_free'), esc(plain('place', 'hy')), ''.join(pols),
        ph, ' hidden' if first['type'] == 'couple' else '', tr('name'), ' hidden' if first['type'] != 'couple' else '', tr('letters'), lim0,
        name_one, name_two, tr('bad'), tr('need'), tr('need_two'), src, tr('cta'), tr('cta_note'))
    dict_ = ('<div class="dict" hidden>%s<span data-k="lim">%s</span><span data-k="lim_two">%s</span>'
             '<span data-k="stone">%s</span><span data-k="wood">%s</span><span data-k="alt_name">%s</span><span data-k="alt_pair">%s</span></div>') % (
        ''.join(names), tr('lim', {'n': '#'}), tr('lim_two'), tr('stone'), tr('wood'), tr('alt_ba'), tr('alt_pair'))
    body = ('<body data-page="insc" data-src="%s"%s>\n<div class="wrap">\n%s<main class="prod">%s%s</main>\n%s%s</div>\n') % (
        src, ' data-soldout' if not free else '', top(), stage, side, dict_, foot())
    title = 'Չկա · %s' % plain('insc', 'hy')
    return head(title, plain('desc', 'hy'), snippet, v, url='https://chka.am/buy') + body + script(v)


# ---------------- /w: обои ----------------
def page_wall(snippet, v):
    def fan_img(k, i):
        if i == 0:
            return '<span class="print lock p%d">%s</span>' % (k + 1, img('%s/wp-lock.webp' % SHOP_DIR, 520, 1166, plain('alt_lock', 'hy'), cls='big'))
        return '<span class="print p%d">%s</span>' % (k + 1, img(wall_name(i, 'm'), 480, 1040, plain('alt_w', 'hy'), cls='big'))
    fan = ''.join(fan_img(k, i) for k, i in enumerate(WALL_FAN_W))
    stage = ('<div class="col-pic"><p class="kicker">%s</p><h1>%s</h1><div class="wpstage">%s%s</div></div>') % (
        tr('hall2'), tr('wp'), fan, tag('<b>16</b><small><span class="pr">$%d</span> · iPhone · Android</small>' % WALL_USD, ' t-wall'))
    thumbs = ''.join(
        '<button type="button" class="th" data-big="../%s" aria-label="%d/16">%s</button>' % (wall_name(i, 'm'), i, img(wall_name(i, 's'), 180, 390, lazy=i > 8))
        for i in range(1, WALL_N + 1))
    side = ('<div class="col-side"><ul class="list">%s</ul><p class="tap">%s</p><div class="thumbs">%s</div>'
            '<div class="cta"><a class="btn" href="/pay/?item=w&amp;src=site">%s</a><p class="note">%s</p></div></div>') % (
        ''.join('<li>%s</li>' % tr(k) for k in ('wp_l1', 'wp_l2', 'wp_l3', 'wp_l4')), tr('wp_tap'), thumbs, tr('buy_w'), tr('buy_w_note'))
    body = ('<body data-page="wall">\n<div class="wrap">\n%s<main class="prod wall">%s%s</main>\n%s</div>\n') % (top(), stage, side, foot())
    return head('Չկա · %s' % plain('wp', 'hy'), plain('desc_w', 'hy'), snippet, v, robots=False, og_img='%s/%s' % (SHOP_DIR, WALL_OG), url='https://chka.am/w') + body + script(v)


# ---------------- /pay и /thanks — для обоих товаров ----------------
def pay(snippet, v, spots, sold):
    title = 'Չկա · %s' % plain('pay_open', 'hy')
    paras = ''.join('<p lang="%s">%s</p>' % (l, esc(plain('pay_open', l))) for l in LANGS)
    hand = ' · '.join('<span lang="%s">%s</span>' % (l, esc(plain('pay_hand', l))) for l in LANGS)
    nos = '<noscript><meta http-equiv="refresh" content="3; url=%s?utm_source=site"></noscript>\n' % POLAR_URL
    free = ','.join(s['id'] for s in spots['spots'] if s['id'] not in sold)
    body = (
        '<body data-page="pay">\n<main class="center"><div class="paybox" data-polar="%s" data-polar-w="%s" data-channels="%s" data-spots="%s" data-fields="%s" data-max="%d">'
        '<span class="logo big" aria-hidden="true">Չկա<i></i></span>%s'
        '<p class="small"><a data-pay-link href="%s?utm_source=site">%s</a></p></div></main>\n'
    ) % (POLAR_URL, POLAR_WALL, ','.join(PAY_CHANNELS), free, ','.join(POLAR_FIELDS), max([5] + [s['max_len'] for s in spots['spots']]), paras, POLAR_URL, hand)
    h = head(title, plain('pay_open', 'hy'), snippet, v)
    return h.replace('<!--chka-analytics-->', nos + '<!--chka-analytics-->', 1) + body + script(v)


def thanks(snippet, v):
    title = 'Չկա · %s' % plain('th_h', 'hy')
    attrs = ' '.join('data-title-%s="%s" data-text-%s="%s"' % (l, esc(plain('share_t', l)), l, esc(plain('share_x', l))) for l in LANGS)
    body = (
        '<body data-page="thanks">\n<div class="wrap">\n%s<main class="center"><div class="paper-card">\n<h1>%s</h1>\n'
        '<div class="th-insc"><p>%s</p>\n<p class="th-sel" hidden><span>%s</span> <b></b></p></div>\n'
        '<div class="th-w" hidden><p>%s</p></div>\n'
        '<div class="th-act"><button type="button" class="btn ghost" data-share data-url="%s" %s><span class="lbl">%s</span><span class="ok">%s</span></button>'
        '<a class="more" href="/shop/">%s</a></div>\n</div></main>\n%s</div>\n'
    ) % (top(back=False), tr('th_h'), tr('th_p', {'date': '<b class="when" data-days="%d">…</b>' % DAYS}), tr('th_sel'), tr('th_w'),
         SHARE_URL, attrs, tr('share'), tr('copied'), tr('th_back'), foot())
    return head(title, plain('th_h', 'hy'), snippet, v) + body + script(v)


def build(sale, snippet, root=ROOT, sold=None, spots=None):
    """{папка: html} — все страницы лавки. sold — проданные места (по умолчанию из building.json), spots — из assets/spots/spots.json."""
    spots = spots or load_spots(root)
    sold = check_sold(sale, sold_from_building() if sold is None else sold, spots)
    v = {'css': asset_v('assets/sale.css', root), 'js': asset_v('assets/sale.js', root)}
    sale = dict(sale, left=len(spots['spots']) - len(sold))
    out = {'shop': page_shop(sale, snippet, v)}
    out.update({f: page_insc(f, sale, snippet, v, spots, sold) for f in CHANNELS})
    out['w'] = page_wall(snippet, v)
    out['pay'] = pay(snippet, v, spots, sold)
    out['thanks'] = thanks(snippet, v)
    return {f: out[f] for f in PAGES}


def hy_lines():
    rows = ['%-12s %s\n%-12s ↳ %s' % (k, val[0], '', val[1]) for k, val in STR.items()]
    rows += ['spot %-7s %s\n%-12s ↳ %s' % (k, val[0], '', val[1]) for k, val in SPOT_NAME.items()]
    rows += ['frame %-6s %s\n%-12s ↳ %s' % (k, val[0], '', val[1]) for k, val in FRAMES.items()]
    return '\n'.join(rows)


def import_shop(root=ROOT):
    """Один раз: картинки обоев для лавки — из пака (work/, вне git) и превью товара (content/products/wallpapers-01/).
    Только уменьшение и вырезка (рисунки — из пака как есть): wp-NN-s.webp (180 px, сетка), wp-NN.webp (480 px, крупно), wp-lock.webp
    (телефон с экраном блокировки из превью 02, углы скруглены по рамке телефона), og-w.jpg (три обоев на бумаге 1200×630)."""
    from PIL import Image, ImageDraw
    out = root / SHOP_DIR
    out.mkdir(parents=True, exist_ok=True)
    files = sorted((root / WALL_PACK).glob('*.jpg'))
    if len(files) != WALL_N:
        raise SystemExit('СТОП: в %s ждём %d обоев, есть %d' % (WALL_PACK, WALL_N, len(files)))

    def save(im, rel, q):
        im.save(root / rel, 'WEBP', quality=q, method=6)
    for i, f in enumerate(files, 1):
        im = Image.open(f).convert('RGB')
        for size, w, q in (('s', 180, 72), ('m', 480, 74)):
            save(im.resize((w, round(w * im.height / im.width)), Image.LANCZOS), wall_name(i, size), q)
    ph = Image.open(root / WALL_LOCK_SRC).convert('RGB').crop(WALL_LOCK_BOX)
    w = 520
    ph = ph.resize((w, round(w * ph.height / ph.width)), Image.LANCZOS).convert('RGBA')
    mask = Image.new('L', (ph.width * 4, ph.height * 4), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, mask.width - 1, mask.height - 1), radius=int(0.135 * mask.width), fill=255)
    ph.putalpha(mask.resize(ph.size, Image.LANCZOS))
    ph.save(out / 'wp-lock.webp', 'WEBP', quality=78, method=6)
    og = Image.new('RGB', (1200, 630), (235, 223, 196))
    for k, i in enumerate((7, 1, 12)):
        im = Image.open(files[i - 1]).convert('RGB')
        im = im.resize((270, round(270 * im.height / im.width)), Image.LANCZOS).crop((0, 0, 270, 560))
        og.paste(im, (195 + k * 285, 35))
    og.save(out / WALL_OG, 'JPEG', quality=82, optimize=True)
    for f in sorted(out.iterdir()):
        print('%-28s %6.1f КБ' % (f.relative_to(root), f.stat().st_size / 1024))


def import_spots(src, root=ROOT):
    """Один раз: из work/money/spots (spots.json, *_crop.png, правки Gemini) и высоких кадров pogos-petros/frames/<КАДР>.png —
    assets/spots/: кадры (окно y ≥ VIEW_Y0), вырезки мест (webp ≤ 40 КБ), примеры «до/после», og.jpg и spots.json (геометрия)."""
    import numpy as np
    import cv2
    from PIL import Image
    src = Path(src)
    raw = {s['id']: s for s in json.loads((src / 'spots.json').read_text(encoding='utf-8'))}
    out = root / SPOTS_DIR
    out.mkdir(parents=True, exist_ok=True)

    def webp(img, path, limit=None, q=78):
        while True:
            img.save(path, 'WEBP', quality=q, method=6)
            if limit is None or path.stat().st_size <= limit or q <= 30:
                return q
            q -= 6

    frames = []
    for fid in FRAMES:
        im = Image.open(root / 'pogos-petros' / 'frames' / ('%s.png' % fid)).convert('RGB')
        W, H = im.size
        view = im.crop((0, VIEW_Y0, W, H))
        h = round(FRAME_W * view.height / view.width)
        webp(view.resize((FRAME_W, h), Image.LANCZOS), out / ('frame-%s.webp' % fid.lower()), 170 * 1024, 74)
        frames.append({'id': fid, 'img': 'frame-%s.webp' % fid.lower(), 'w': FRAME_W, 'h': h, 'src_size': [W, H], 'view_y0': VIEW_Y0})
    spots = []
    for sid in WHERE:
        s = raw[sid]
        W, H = s['frame_size']
        x0, y0, x1, y1 = s['crop_box']
        crop = Image.open(src / s['crop']).convert('RGB')
        webp(crop.resize((CROP_W, CROP_W), Image.LANCZOS), out / ('%s.webp' % sid), 40 * 1024, 72)
        spots.append({'id': sid, 'frame': s['frame'], 'type': s['type'],
                      'x': round(100 * s['x'] / W, 2), 'y': round(100 * (s['y'] - VIEW_Y0) / (H - VIEW_Y0), 2),
                      'cx': round((s['x'] - x0) / (x1 - x0), 3), 'cy': round((s['y'] - y0) / (y1 - y0), 3),
                      'max_len': SPOT_MAX[sid], 'crop': '%s.webp' % sid, 'sold': False})

    def composite(crop_name, edit_name):
        """Правка Gemini → совмещение с вырезкой (ECC) → только пятно надписи в мягком прямоугольнике (как deliver_inscription)."""
        c = np.array(Image.open(src / crop_name).convert('RGB'))
        h, w = c.shape[:2]
        if not edit_name:
            return c
        g = np.array(Image.open(src / edit_name).convert('RGB').resize((w, h), Image.LANCZOS))
        a = cv2.cvtColor(c, cv2.COLOR_RGB2GRAY).astype(np.float32) / 255
        b = cv2.cvtColor(g, cv2.COLOR_RGB2GRAY).astype(np.float32) / 255
        M = np.eye(2, 3, dtype=np.float32)
        _, M = cv2.findTransformECC(a, b, M, cv2.MOTION_AFFINE, (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 200, 1e-6), None, 5)
        gw = cv2.warpAffine(g, M, (w, h), flags=cv2.INTER_LINEAR + cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REFLECT)
        d = np.abs(gw.astype(np.float32) - c.astype(np.float32)).max(-1)
        circ = np.zeros((h, w), np.uint8)
        cv2.circle(circ, (w // 2, h // 2), int(0.45 * w), 1, -1)
        m0 = cv2.morphologyEx(((d > 30) & (circ > 0)).astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        n, _, st, _ = cv2.connectedComponentsWithStats(cv2.dilate(m0, np.ones((25, 25), np.uint8)), 8)
        j = 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))
        x, y, w2, h2 = st[j, :4]
        m = np.zeros((h, w), np.float32)
        cv2.rectangle(m, (max(0, x - 12), max(0, y - 12)), (min(w - 1, x + w2 + 12), min(h - 1, y + h2 + 12)), 1, -1)
        al = np.clip(cv2.GaussianBlur(m, (0, 0), 8) * 1.2, 0, 1)[..., None]
        return (c * (1 - al) + gw * al).astype(np.uint8)

    for name, crop_name, edit_name in EXAMPLES:
        webp(Image.fromarray(composite(crop_name, edit_name)), out / name, 60 * 1024, 74)
    after = Image.open(out / 'ex-b1-1.webp').convert('RGB').resize((630, 630), Image.LANCZOS)
    og = Image.new('RGB', (1200, 630), (241, 230, 207))
    og.paste(after, (570, 0))
    fr = Image.open(out / 'frame-b.webp').convert('RGB')
    fr = fr.resize((560, round(560 * fr.height / fr.width)), Image.LANCZOS).crop((0, 0, 560, 630))
    og.paste(fr, (0, 0))
    og.save(out / OG, 'JPEG', quality=82, optimize=True)
    d = {'frames': frames, 'spots': spots}
    (out / 'spots.json').write_text(public_json(d, set()), encoding='utf-8')
    for f in sorted(out.iterdir()):
        print('%-28s %6.1f КБ' % (f.relative_to(root), f.stat().st_size / 1024))


def hub_text(root=ROOT):
    """index.html с маленькой ссылкой «Лавка музея» в шапке (build_pages.hub_with_shop_link)."""
    return bp.hub_with_shop_link((root / 'index.html').read_text(encoding='utf-8'))


def write_all(pages, spots_text, dest, check, hub=None):
    bad = []
    items = list(pages.items()) + [(None, spots_text)] + ([('index.html', hub)] if hub is not None else [])
    for folder, text in items:
        if folder == 'index.html':
            f, name = dest / 'index.html', 'index.html'
        elif folder is None:
            f, name = dest / SPOTS_JSON, SPOTS_JSON
        else:
            f, name = dest / folder / 'index.html', '%s/index.html' % folder
        if check:
            if not f.is_file() or f.read_text(encoding='utf-8') != text:
                bad.append(name)
            continue
        f.parent.mkdir(parents=True, exist_ok=True)
        if f.is_file() and f.read_text(encoding='utf-8') == text:
            continue
        f.write_text(text, encoding='utf-8')
        print('записано: %s (%d Б)' % (name, len(text.encode('utf-8'))))
    return bad


def main():
    ap = argparse.ArgumentParser(description='shop/, buy/, t/, i/, f/, w/, pay/, thanks/ + assets/spots/spots.json + ссылка лавки на главной из одного шаблона')
    ap.add_argument('--check', action='store_true', help='не писать: файлы на диске == шаблон?')
    ap.add_argument('--hy-lines', metavar='FILE', help='выгрузить армянские строки на вычитку')
    ap.add_argument('--import-spots', metavar='DIR', help='картинки assets/spots/ из work/money/spots (один раз)')
    ap.add_argument('--import-shop', action='store_true', help='картинки обоев assets/shop/ из пака и превью товара (один раз)')
    ap.add_argument('--out', metavar='DIR', help='пробная сборка в DIR (только html и spots.json; главная не пишется)')
    ap.add_argument('--demo-sold', metavar='ID', action='append', default=[], help='с --out: отметить место проданным (только для снимков)')
    a = ap.parse_args()
    if a.hy_lines:
        Path(a.hy_lines).write_text(hy_lines() + '\n', encoding='utf-8')
        print('армянских строк: %d -> %s' % (len(STR) + len(SPOT_NAME) + len(FRAMES), a.hy_lines))
        return
    if a.import_spots:
        import_spots(a.import_spots)
        return
    if a.import_shop:
        import_shop()
        return
    if a.demo_sold and not a.out:
        raise SystemExit('СТОП: --demo-sold только вместе с --out (building.json не трогаем)')
    miss = [f for f in ASSETS if not (ROOT / f).is_file()]
    if miss:
        raise SystemExit('СТОП: нет файлов: %s' % ', '.join(miss))
    sale = sale_block()
    spots = load_spots()
    sold = sold_from_building()
    if a.demo_sold:
        sold = sold + a.demo_sold
        sale = dict(sale, left=sale['left'] - len(a.demo_sold))
    pages = build(sale, analytics(), sold=sold, spots=spots)
    spots_text = public_json(spots, set(sold))
    dest = Path(a.out) if a.out else ROOT
    bad = write_all(pages, spots_text, dest, a.check, hub=None if a.out else hub_text())
    if a.check:
        if bad:
            print('не совпадает с шаблоном: %s — python3 tools/build_sale_pages.py' % ', '.join(bad))
            sys.exit(1)
        print('OK: %d страниц, %s и ссылка лавки на главной == шаблон' % (len(pages), SPOTS_JSON))


if __name__ == '__main__':
    main()
