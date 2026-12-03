#!/usr/bin/env python3
"""credits.md из assets/credits.json — только фото, которые реально лежат в assets/photos/ (их берёт ролик)."""
import json, os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
C = json.load(open(os.path.join(ROOT, "assets", "credits.json")))
used = sorted(f for f in os.listdir(os.path.join(ROOT, "assets", "photos")) if f.endswith(".jpg"))
L = ["# Авторы и лицензии (образцы роликов для заведений)", "",
     "## Фото",
     "Все фото — CC0 1.0 или Public Domain Mark: коммерческое использование и правка без условий, указание автора не обязательно",
     "(всё равно указываем). Найдены через Openverse (api.openverse.org), скачивает `tools/photos.py get <id>` (только cc0/pdm).", "",
     "| файл | автор | источник | лицензия | ролик |", "|---|---|---|---|---|"]
where = {"sear.jpg": "A", "bread2.jpg": "A", "chef1.jpg": "A", "cof1.jpg": "A", "cof2.jpg": "A", "int5.jpg": "A",
         "gourmet.jpg": "B", "flatlay.jpg": "B", "herbs.jpg": "B", "spices.jpg": "B"}
for f in used:
    c = C[f]
    L.append(f"| {f} | {c['author']} | [{c['source']}]({c['page']}) | {c['license']} | {where.get(f, '—')} |")
L += ["", "Лица крупно в кадре не используются (chef1 — только руки и тарелки).", "",
      "## Музыка",
      "- A — `content/music/pogos-walk-110.mp3`, B — `content/music/lenin-pulse-116.mp3`: из каталога `content/music/catalog.json`",
      "  (Eleven Music, платный тариф ElevenLabs — свои ролики и посты; без вокала, verified).",
      "  Для настоящего заказа клиента — проверить, что тариф ElevenLabs на момент генерации разрешает коммерческое использование для третьих лиц, или взять трек свободной библиотеки с лицензией.", "",
      "## Звуки",
      "- `content/sfx/`: pop_soft-ui, pop_drop-1/2, tick_2, click_tap — Pixabay Content License; paper_card-1, paper_slide-2 — ElevenLabs Sound Effects (см. `content/sfx/SOURCES.md`).", "",
      "## Голос (ролик A)",
      "- ElevenLabs, голос Roger (premade), `tools/vo_eleven.py client-sample-a`; текст — `content/vo/client-sample-a.txt`.", "",
      "## Шрифты",
      "- Noto Serif Armenian, Noto Serif, Noto Sans Armenian — SIL Open Font License 1.1 (`remotion/public/fonts/LICENSE-OFL.txt`).", "",
      "## Заведение",
      "- «Ծիրանաբակ / Tsiranabak» — вымышленное, логотип — типографика и кружок-абрикос кодом. Адрес «Սարյան 00», телефон «+374 00 000 000», дата 14.12 — заглушки.",
      "- Remotion — бесплатная лицензия для частного лица / компании до 3 человек (https://www.remotion.dev/license)."]
open(os.path.join(ROOT, "credits.md"), "w").write("\n".join(L) + "\n")
print("credits.md:", len(used), "фото")
