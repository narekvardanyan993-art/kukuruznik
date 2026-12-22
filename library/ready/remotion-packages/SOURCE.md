# Пакеты Remotion и готовые элементы (каталог, без скачивания)

У нас стоит remotion 4.0.543. Ставить пакеты той же версии: `npm i @remotion/<имя>@4.0.543 --save-exact`.

Лицензия Remotion (LICENSE.md в пакете remotion 4.0.550): бесплатно, в том числе для коммерции, для частного лица, компании до 3 сотрудников и некоммерческих организаций. Компании крупнее нужна платная Company License.

| пакет | лицензия | для чего у нас |
|---|---|---|
| @remotion/transitions | Remotion | TransitionSeries: fade, slide (наш push), wipe, flip, clockWipe, iris; сюда же шейдеры gl-transitions |
| @remotion/light-leaks | Remotion | мягкая засветка на стыке «архивных» сцен |
| @remotion/noise | MIT | живое «дыхание» бумаги и лёгкий дрейф объектов, чтобы кадр не стоял (П69) |
| @remotion/paths | MIT | рисование линии по пути: подпись, стрелка, маршрут на карте (evolvePath) |
| @remotion/shapes | MIT | круги, стрелки, звёзды-отметки в SVG |
| @remotion/motion-blur | MIT | размытие движения у push и быстрых вылетов |
| @remotion/layout-utils | MIT | подгонка текста под ширину (fitText), перенос строк |
| @remotion/animation-utils | MIT | анимация CSS-свойств (transform, цвет) |
| @remotion/google-fonts | MIT | шрифты; у нас свои woff2 в fonts/ — надёжнее офлайн |
| @remotion/lottie | Remotion | Lottie-анимации, когда будут файлы (см. ВОПРОС) |
| @remotion/starburst | Remotion | лучи — не наш стиль, не брать |

## Remotion Elements (remotion.dev/elements) — готовые компоненты

Ставятся командой `npx remotion elements use <страница> --composition <id> --yes` (нужен Remotion ≥ 4.0.547 и доступ к remotion.dev). Лицензия на страницах не указана — считать частью Remotion, перед первым применением спросить советника.

Подходят по темам: Paper Texture (фон бумаги), Circle Marker, Crossed Off, Strike Through, Text Marker (рисованные пометки по тексту), Peel и Tear apart (отрыв, «до/после»), Polaroid Pictures (архивные фото), News Article Highlight (вырезка из газеты), Number Counter и Line Chart (цифры, рост).
Не брать: Watercolor Map — тайлы Stamen под CC BY 3.0 и данные OSM под CC BY-SA требуют подписи в кадре; вместо неё наши карты Natural Earth.

## Другие библиотеки элементов

Remocn (remocn.dev), snapcn, Lexington Themes, Banger Elements — лицензия на страницах не указана. Только как образец приёма (например, Remocn: ink-arrow, scribble-circle, paper-wobble, crumple-toss, layered-cutout, before-after), код не копировать до ответа советника.
