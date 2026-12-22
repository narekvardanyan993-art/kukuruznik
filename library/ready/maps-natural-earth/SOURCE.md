# Карты: Natural Earth (через world-atlas)

- Источник: npm `world-atlas@2.0.2` (github.com/topojson/world-atlas) — TopoJSON из Natural Earth 4.1.0 (naturalearthdata.com).
- Лицензия: данные Natural Earth — общественное достояние (public domain); упаковка world-atlas — ISC (LICENSE). Указывать автора не нужно.
- Код к ним: d3-geo и topojson-client (ISC, npm). Пример: render-map.example.mjs — карта региона в цветах бумаги, страна выделена, пунктирный маршрут между городами.
- Файлы: countries-10m.json (подробные границы, для крупного плана), countries-50m.json, land-50m.json (контур суши для общего плана).
- Превью: preview.png (Кавказ, Армения, маршрут Ереван → Гюмри → Ванадзор).
- Для чего: «где это было», маршруты, «город на карте», наезд с карты на город (вместе с переходом CrossZoom).
- Важно: границы спорных территорий в Natural Earth — условные. Для спорных мест рисовать без границ или брать только контур суши.
