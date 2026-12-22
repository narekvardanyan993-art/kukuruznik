# gl-transitions (12 из 125)

- Источник: npm `gl-transitions@1.76.1` (github.com/gl-transitions/gl-transitions).
- Лицензия: MIT (файл LICENSE); InvertedPageCurl — BSD 3 Clause (Hewlett-Packard), текст в заголовке шейдера.
- Для чего: GLSL-переходы между сценами, 0,3–0,5 с (П65). В Remotion — через WebGL-холст или @remotion/transitions с presentation на шейдере.
- Превью: preview.png (кадры p=0.2/0.4/0.6/0.8, А → Б в наших цветах).
- Авторы в кадре и в подписи не указываются (MIT/BSD это не требуют; уведомление хранится здесь).

| переход | автор | лицензия | где применить |
|---|---|---|---|
| directional-easing | Max Plotnikov | MIT | push с инерцией (вход/выход «пуш») |
| Directional | Gaëtan Renaudeau | MIT | простой сдвиг кадра |
| DirectionalScaled | Thibaut Foussard | MIT | сдвиг с уменьшением — «отъезд» к следующей сцене |
| directionalwipe | gre | MIT | мягкая шторка — «до/после» |
| perlin | Rich Harris | MIT | чернильное пятно расползается — переход «ink» |
| undulatingBurnOut | pthrasher | MIT | клякса/печать из центра |
| InvertedPageCurl | Hewlett-Packard | BSD 3 Clause | переворот страницы — документы, архив |
| BookFlip | hong | MIT | разворот книги — главы, даты |
| windowslice | gre | MIT | жалюзи — смена списка/таблицы |
| CrossZoom | rectalogic | MIT | наезд в деталь (карта → город) |
| fadegrayscale | gre | MIT | уход в ч/б — «прошлое», архивное фото |
| FilmBurn | Anastasia Dunbar | MIT | засветка старой плёнки — хроника |

Отброшены после превью: burn, luminance_melt, tangentMotionBlur, LinearBlur (грязь/засветка, не наш стиль).
