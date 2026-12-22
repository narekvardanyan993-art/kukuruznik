#!/usr/bin/env python3
"""Монтажёр — ОДИН модуль гейтов студии (план советника 19.12, шаг 1, Duet B). Книга правил — docs/STUDIO-RULES.md.

Каждое правило книги — запись в RULES ниже: номер П…, текст, причина, владелец, этап, откуда (старые номера), статус, гейт.
Таблица в книге СОБИРАЕТСЯ из RULES (`book --write`), поэтому книга и гейты не могут разойтись: `rules` красный, если
файл книги отличается от собранного, у действующего правила нет гейта (кроме помеченных «глазом»), старый номер встречается
дважды или новый номер повторяется.

  python3 tools/studio_gates.py check content/studio/ИМЯ [--mp4 ФАЙЛ] [--words ФАЙЛ] [--json]   # все гейты ролика; код 1 — красный
  python3 tools/studio_gates.py rules                     # книга = гейты, нет дублей номеров; код 1 — расхождение
  python3 tools/studio_gates.py book --write              # пересобрать таблицу правил в docs/STUDIO-RULES.md
  python3 tools/studio_gates.py map С21                   # куда ушло старое правило (С…, S…, G…, R…)
  python3 tools/studio_gates.py version                   # версия студии (docs/STUDIO-CHANGELOG.md) и её метка git

Этапы и чем проверяются:
  story   — tools/studio_story.py check (Duet A): S1–S13 → П1–П13 (номер П пишется перед текстом гейта)
  board   — content/remotion/src/scenes/board_check.mjs --json (Duet A): G1–G16 → П20–П35
  voice   — words.json голоса одним куском (content/vo/ИМЯ-words.json): паузы и скорость чтения
  mp4     — готовый ролик: ffprobe/ffmpeg (размер, длина, громкость, пик, LRA, цифровая тишина)
  library — library/cards/*.json: поля карточки, статусы, конфликты; разовые kit-скрипты под ролик
Порогов в этом файле не ослаблять: правило меняется только в RULES вместе с книгой и с записью причины.
"""
import glob
import json
import os
import re
import subprocess
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOOK = os.path.join(REPO, 'docs', 'STUDIO-RULES.md')
CARDS = os.path.join(REPO, 'library', 'cards')
BOARD_CHECK = os.path.join(REPO, 'content', 'remotion', 'src', 'scenes', 'board_check.mjs')
START, END = '<!-- rules:start (собирает tools/studio_gates.py book --write; руками не править) -->', '<!-- rules:end -->'

# ---- пороги (у каждого — правило книги) ----
LUFS, LUFS_TOL = -14.0, 1.0      # П42: громкость −14 LUFS (С17); допуск ±1 LU — мой, у С17 допуска не было
TRUE_PEAK = -1.0                  # П42: пик ≤ −1 dBTP (С17)
LRA_MAX = 8.0                     # П43: диапазон громкости ≤ 8 LU (С19, EBU R128)
SAFE_WIN = (120, 880, 300, 1240)   # П74: окно смысла в кадре 1080×1920 (x0, x1, y0, y1)
SWIPE_DIFF, SWIPE_SAME, SWIPE_MAX = 14.0, 6.0, 0.8   # П76: всплеск разницы кадров ≤ 0,8 с, а до и после — та же картинка (средняя разница < 6)
VOID_BG, VOID_LIGHT, VOID_SEC, VOID_TAIL = 0.72, 185, 1.0, 2.5   # П78: ≥ 72 % окна — ровный светлый фон, дольше 1 с
FINAL_SIM = 0.30   # П79: похожесть финала (триграммы букв) или та же «формула» (первые два слова / «…, թե՞ …»)
EMPTY_MIN, EMPTY_SEC, EMPTY_TAIL = 0.12, 1.1, 2.5   # П75: доля «картинки» в окне < 0.12 дольше 1,1 с; хвост 2,5 с не считается
SILENCE_DB, SILENCE_FRAMES = -60.0, 2   # П44: нет цифровой тишины ниже −60 dBFS дольше 2 кадров (С18)
SIZE = (1080, 1920)               # П45: кадр 1080×1920
LEN = (20.0, 35.0)                # П46: длина ролика 20–35 с (цель истории 20–25 с + финал; мой порог, спор длин — в книге)
GAP_MAX = 1.5                     # П36: пауза между словами голоса ≤ 1,5 с (С37); паузу смысла С21 не вставляем (Нарек 19.12)
VOICE_IN, STAKE_AT = 1.0, 5.0     # П38: голос входит ≤ 1,0 с, вторая фраза ≤ 5,0 с (С35)
PHRASE_END = '։՞.?!…'             # конец фразы в words.json — по знаку в конце слова
PACE = (2.0, 3.0)                 # П39: средняя длина сцены (советник 19.12)
CPS_MAX = 17.0                    # П37: ≤ 17 знаков в секунду речи (С25)
MOTTO = 'Չկա, բայց կա'
CARD_FIELDS = ('id', 'title', 'section', 'status', 'what', 'source', 'owner', 'date', 'version', 'conflicts', 'demo', 'measure')
CARD_STATUS = ('кандидат', 'на пробе', 'принят', 'отклонён')
CARDS_PER_DAY = 5                 # П50: входная дверь — не больше 5 кандидатов в день от одного владельца
# разовые машинки, что уже есть (заморожены, П51). Новых не бывает — всё новое карточкой в общий движок.
KIT_FROZEN = {'content/remotion/src/kit'}

R = lambda n, text, why, owner, stage, old, gate, status='действует': dict(id='П%d' % n, text=text, why=why, owner=owner, stage=stage,
                                                                           old=old, gate=gate, status=status)
RULES = [
    # --- сценарий (Duet A, tools/studio_story.py; номер S — внутри сообщения гейта) ---
    R(1, 'Фраза ≤ 9 слов (hy и ru) — СНЯТО', 'Нарек 20.12: ясность выше краткости (П15); гейт S1 Duet A больше не красный', 'A', 'story',
      ['S1'], 'S1', 'снято'),
    R(2, 'Первая и последняя фраза — не вопрос', 'правило 10.12: вопрос в начале стал шаблоном', 'A', 'story', ['S2'], 'S2'),
    R(3, 'Крючок: число и место из facts.json', 'r12: потеря + число + место с первой фразы', 'A', 'story', ['S3'], 'S3'),
    R(4, 'Каждая фраза ссылается на факт с источником', 'без источника не говорим', 'A', 'story', ['S4'], 'S4'),
    R(5, 'Числа в тексте — только из фактов фразы', 'число «на глаз» — ошибка в эфире', 'A', 'story', ['S5'], 'S5'),
    R(6, 'Роли идут в порядке рамки, девиз последний', 'рамка рассказа держит напряжение', 'A', 'story', ['S6'], 'S6'),
    R(7, 'Поворот на 55–65 % текста', 'развязка не в середине (советник 19.12: С36 снят)', 'A', 'story', ['S7'], 'S7'),
    R(8, 'Связки «но / поэтому», не «и потом»', 'цепочка причин, а не список', 'A', 'story', ['S8'], 'S8'),
    R(9, 'Раскрытие после поворота и закрывает крючок', 'незакрытый вопрос = обман зрителя', 'A', 'story', ['S9'], 'S9'),
    R(10, 'Голос в цели длины истории по оценке до записи', 'короткий ролик досматривают', 'A', 'story', ['S10'], 'S10'),
    R(11, 'Никого не обвинять (словарь 17.12)', 'решение Нарека 17.12: тон уважительный', 'A', 'story', ['S11'], 'S11'),
    R(12, 'Живых людей не называть', 'ПРАВИЛА для Duet A и B, п. 6', 'A', 'story', ['S12'], 'S12'),
    R(13, 'Угол: факт с неожиданностью ≥ 2 в крючке и в раскрытии', 'очевидное не стоит ролика', 'A', 'story', ['S13'], 'S13'),
    R(15, 'Фраза — законченная мысль, понятная с первого раза; без обрывов; субтитры — целыми смысловыми кусками', 'Нарек 20.12: «текст '
          'непонятный, местами обрывается»', 'A', 'story', [], 'глазом'),
    R(14, 'Девиз «Չկա, բայց կա» — последней фразой голоса, ровно один раз', 'девиз во всех финалах (Нарек 07.12)', 'A', 'story',
      ['С28'], 'motto'),
    # --- раскадровка (Duet A, board_check.mjs; номер G — внутри сообщения гейта) ---
    R(20, 'Тип сцены — из грамматики', 'одна студия, ничего «под ролик»', 'A', 'board', ['G1'], 'G1'),
    R(21, 'Один тип сцены не два раза подряд', 'одинаковые кадры усыпляют', 'A', 'board', ['G2', 'С57'], 'G2'),
    R(22, 'Фото ≤ 25 % времени ролика', 'долгое фото — провал v13', 'A', 'board', ['G3'], 'G3'),
    R(23, 'Сцена 2–6 с', 'дать дочитать и не тянуть', 'A', 'board', ['G4', 'С6'], 'G4'),
    R(24, 'Первое событие сцены ≤ 0,3 с', 'кадр 0 — уже событие', 'A', 'board', ['G5', 'С1', 'С63'], 'G5'),
    R(25, 'Фото — со свободной лицензией; автор и лицензия — в данных доски и в подписи поста, в кадре подписей авторов нет',
      'ПРАВИЛА п. 6; Нарек 20.12: «текст авторов внизу — нафиг, так не делают»', 'A', 'board', ['G6'], 'G6'),
    R(26, 'Предмет фото целиком в окне, деталь внутри предмета', 'предмет не выпадает из рамки', 'A', 'board', ['G7', 'С41'], 'G7'),
    R(27, 'Карта — OpenStreetMap с «© OpenStreetMap», у точки подпись', 'лицензия ODbL', 'A', 'board', ['G8'], 'G8'),
    R(28, 'Сцена ссылается на факты', 'на экране — то, что говорит голос', 'A', 'board', ['G9'], 'G9'),
    R(29, 'Подписи коротки: деталь ≤ 18 знаков, финал ≤ 5 слов', 'один текст за раз, дочитывают', 'A', 'board', ['G10', 'С58'], 'G10'),
    R(30, 'Годы и счётчик — только из фактов сцены', 'число «на глаз» — ошибка', 'A', 'board', ['G11'], 'G11'),
    R(31, 'Документ с источником, словами под маркер, ≤ 7 строк', 'цитата только с источником', 'A', 'board', ['G12'], 'G12'),
    R(32, 'В ролике есть рисованная схема (карта, линия времени, документ)', 'схема на глазах держит лучше фото', 'A', 'board',
      ['G13'], 'G13'),
    R(33, 'Кадр 0 — здание целиком, последняя сцена — финал', 'нижняя планка r12', 'A', 'board', ['G14'], 'G14'),
    R(34, 'Длина доски в цели истории', 'то же, что П10, по сценам', 'A', 'board', ['G15'], 'G15'),
    R(35, 'Каждая фраза — своя сцена, по порядку', 'каждая фраза голоса = событие на экране', 'A', 'board', ['G16'], 'G16'),
    # --- голос (Duet A пишет; гейт по words.json — Duet B) ---
    R(36, 'Пауза между словами голоса ≤ 1,5 с; паузы перед последней фразой не вставлять', 'никакой искусственной тишины, '
      'ритм держит музыка (Нарек 19.12)', 'A', 'voice', ['С37', 'С21 (снято)'], 'voice_gaps'),
    R(37, 'Скорость чтения ≤ 17 знаков в секунду речи', 'Netflix: 17 зн/с — дочитывают', 'A', 'voice', ['С25'], 'voice_cps'),
    R(38, 'Голос входит ≤ 1,0 с, вторая фраза начинается ≤ 5,0 с', 'без приветствия, ставка сразу', 'A', 'voice', ['С35'], 'voice_start'),
    R(39, 'Средняя длина сцены 2–3 с (событие сцены ≤ 0,3 с — П24)', 'темп студии (советник 19.12; SKILL §0б и §0в сняты)', 'A', 'board',
      [], 'pace'),
    R(40, 'Значки только рисуются на сцене; вставные иконки (наборы значков, Lottie) запрещены', 'рисовать, а не вставлять (советник 19.12)',
      'A', 'board', [], 'icons'),
    R(41, 'Выход 60 к/с; ВСЁ движение плавно, каждый кадр — без «двоек», posterize и ступенек; линия рисуется непрерывно; быстрая камера — '
          'с лёгким размытием', 'Нарек 20.12: «как будто 5 к/с, ноль плавности» (правило «12 поз в секунду» отменено)', 'A', 'board', [], 'fps'),
    R(69, 'Нет сцены без движения дольше 0,5 с', 'Gemini-зритель 19.12: карточка зависает — проседает темп', 'A', 'mp4', [], 'mp4_freeze'),
    R(70, 'Графика опережает своё слово голоса на 0,1–0,2 с, не позже', 'Gemini-зритель 19.12: слово и контур появлялись позже голоса',
      'A', 'board', [], 'lead'),
    R(71, 'Переход с инерцией (движение уходящей сцены продолжается в следующую), без чёрного кадра', 'Gemini-зритель 19.12: провал в чёрный '
          'и скачки «без инерции»', 'A', 'mp4', [], 'mp4_black'),
    # --- готовый ролик (Duet B, ffmpeg) ---
    R(42, 'Громкость −14 LUFS ±1, пик ≤ −1 dBTP', 'платформы выравнивают: тише — теряем, громче — хрипит', 'B', 'mp4', ['С17'], 'mp4_loud'),
    R(43, 'Диапазон громкости ≤ 8 LU', 'тихие куски пропадают на телефоне (EBU R128)', 'B', 'mp4', ['С19'], 'mp4_lra'),
    R(44, 'Нет цифровой тишины ниже −60 dBFS дольше 2 кадров', 'ноль слышен как поломка', 'B', 'mp4', ['С18'], 'mp4_silence'),
    R(45, 'Кадр 1080×1920', 'вертикальные платформы', 'B', 'mp4', [], 'mp4_size'),
    R(46, 'Длина ролика 20–35 с', 'цель истории + финал', 'B', 'mp4', [], 'mp4_len'),
    # --- библиотека и порядок (Duet B) ---
    R(50, 'Карточка: все поля, статус из четырёх, отклонённая — с причиной, конфликты — существующие id, '
          'новых кандидатов ≤ 5 в день от владельца', 'входная дверь: больше источников — умнее, а не хаотичнее', 'B', 'library', [], 'cards'),
    R(51, 'Нет новых разовых машинок под ролик (*kit* вне замороженных)', 'мастерство копится только в одном движке', 'B', 'library',
      [], 'kits'),
    # --- перенос на шаге 2 (Duet B: звук, стиль) и шаге 3; гейта пока нет ---
    R(60, 'Звук на каждое рисованное событие, синхронно с кадром ±1 кадр; −18…−12 dB к голосу, не громче −9 dB; один звук не два события подряд; '
          'финал — аккорд под девиз и звуковой логотип chka.am', 'Gemini-зритель 19.12: «звучит плоско, мало акцентов под графические удары»',
      'B', 'sound', ['С31', 'С43', 'С71'], 'sound_plan'),
    R(61, 'Удар на склейке ≤ 30 % склеек; один файл с одной высотой ≤ 2 раз; ≥ 2 J-cut', 'удар на каждой склейке — дешёвый трейлер; '
      'одинаковый щелчок — машина; ухо готовит глаз', 'B', 'sound', ['С14', 'С15', 'С16'], 'sound_plan'),
    R(62, 'Музыка без вокала и по дуге истории; под голосом ≤ −8 dB; атмосфера ≤ −24 dB; обработка голоса', 'дуга задана в sound/events.json, '
      'сведение — сборка шага 3', 'B', 'sound', ['С40', 'С26', 'С17'], 'шаг 3', 'перенос'),
    R(63, 'Звуки только с понятной лицензией, атмосфера места', 'ПРАВИЛА п. 6 для звука', 'B', 'sound', ['С20'], 'шаг 3', 'перенос'),
    R(64, 'Цвет, шрифт, линия, движение и громкость — только из style/tokens.ts; тушь ≥ 7:1, приглушённый и акцент ≥ 4,5:1 к бумаге; '
      'один акцентный цвет', 'одна студия — один вид; новый цвет в сцене — красный', 'B', 'style',
      ['С38', 'С59', 'С60', 'С61', 'С64', 'С69'], 'style_tokens'),
    R(65, 'Переходы по паре «откуда → куда» (transitions/pairs.json): 0,3–0,5 с с инерцией — линия перетекает или сцена въезжает; '
          'прямого реза и чёрного нет', 'Нарек 20.12: «переход сцен 0,3–0,5 с с инерцией»', 'B', 'style', [], 'transitions'),
    R(72, 'Движение не хуже рилсов Нарека по линейке (style/ruler.json): застывших кадров в движении ≤ 10 %, скорость, доля кадра в движении, '
          'вход элемента — быстрый старт и мягкая посадка', 'Нарек 20.12: «анимации слабые и медленные»; Gemini плавность не видит', 'B', 'mp4',
      [], 'ruler'),
    R(73, 'Субтитры — всегда самый верхний слой: поверх них в кадре ничего нет', 'Нарек 20.12: «текст покрывается чем-то невидимым»',
      'A', 'board', [], 'subs_top'),
    R(74, 'Окно смысла: текст и всё важное — внутри x 120–880, y 300–1240 (кадр 1080×1920), с запасом от краёв',
      'Нарек 20.12 04:03: «слишком близко» — площадки добавляют свой зум и обрезку', 'A', 'board', [], 'safe_window'),
    R(76, 'Свайп-переход — только на настоящей смене кадра; на одном и том же плане свайп не повторять',
      'Нарек 20.12 14:16, п. 1: свайп срабатывает пару раз на одном кадре — выглядит как сбой', 'B', 'mp4', [], 'mp4_swipe_same'),
    R(77, 'Вырезка — только чистая: край ровный (шероховатость ≤ 0,03, tools/cutout.py edge_score); иначе фото целиком, не вырезать',
      'Нарек 20.12 14:16, п. 2: края кривые, особенно на белом фоне', 'B', 'board', [], 'cut_edges'),
    R(78, 'Вырезка не висит в пустоте: под предметом фактура, тень, окружение; светлый пустой фон вокруг предмета дольше 1 с нельзя',
      'Нарек 20.12 14:16, п. 3: пустой белый фон с картинкой в центре «сразу глаз режет»', 'B', 'mp4', [], 'mp4_void'),
    R(79, 'Финальная фраза не повторяет формулу финалов последних 5 роликов (content/studio/finals.json)',
      'Нарек 20.12 14:16: Африкяны и Гефсимания одинаковы по смыслу («что такое Х — камни или место?»)', 'A', 'voice', [], 'final_repeat'),
    R(80, 'Рамка рассказа (story.json frame или story-meta.json) — не из последних 5 роликов журнала library/story-log.json',
      'Нарек 20.12 19:46: «ролики по сценарию очень похожи» — форма рассказа из разных рамок, одна рамка не чаще 1 раза на 5', 'A', 'voice', [], 'story_frame'),
    R(81, 'Тип финала (вопрос, тёплая мысль, неожиданный факт, тишина и слово, посмотреть вокруг, фраза-память) — не из последних 3 роликов; вопрос не чаще 1 на 4',
      'Нарек 20.12 19:46: «особенно конец — у всех вопрос почти одинаковый»', 'A', 'voice', [], 'final_type'),
    R(82, 'Тип первой фразы (вопрос, цифра, шок, «представь…», образ) — не как у прошлого ролика; не начинать каждый раз с «Ինչո՞ւ»',
      'Нарек 20.12 19:46, п. 4', 'A', 'voice', [], 'first_type'),
    # Студия 2.0 (T04): гейты приёмов Duet A (A-РЕФ, grammar.mjs FX1–FX9) получили номера книги — раньше доска отдавала их как «П?»
    R(83, 'Приём-слой сцены — из списка приёмов студии (fx.tsx); тон только light / dark', 'одна студия, ничего «под ролик»', 'A', 'board', ['FX1'], 'FX1'),
    R(84, 'Тёмная сцена (смена полярности) — одна на ролик, не первая и не финал', 'смена полярности работает один раз', 'A', 'board', ['FX2'], 'FX2'),
    R(85, 'Сетка — не больше чем на половине сцен, метка ≤ 28 знаков', 'фон не становится шумом', 'A', 'board', ['FX3'], 'FX3'),
    R(86, 'Боке — одно слово, не больше 2 сцен', 'приём заметят и он устареет', 'A', 'board', ['FX4'], 'FX4'),
    R(87, 'Рывок слова — не на первой сцене и не больше 2 на ролик', 'иначе это не акцент, а дёрганье', 'A', 'board', ['FX5'], 'FX5'),
    R(88, 'Рамка выделения и Г-выноска — в безопасном кадре, подпись ≤ 16 знаков', 'выноска не уходит под кнопки', 'A', 'board', ['FX6'], 'FX6'),
    R(89, 'J-cut не у первой сцены; тяжёлый удар J-cut — один, на главном повороте', 'удар на каждой склейке теряет силу', 'A', 'board', ['FX7'], 'FX7'),
    R(90, 'Трещина — только по фото и только с фактом о сносе', 'снос показываем на самом здании и по факту', 'A', 'board', ['FX8'], 'FX8'),
    R(91, 'Звуки приёмов есть в паке звуков', 'без файла звук молча пропадает', 'A', 'board', ['FX9'], 'FX9'),
    R(75, 'Нет пустых кадров: в окне смысла есть картинка, а не только текст и линии, дольше 1,1 с подряд нельзя (кроме последних 2,5 с — концевой карточки)',
      'Нарек 20.12 04:03: «экран не должен быть пустым» (пустой план «Տեղը երկար դատարկ մնաց»)', 'A', 'mp4', [], 'mp4_empty'),
    R(68, 'На готовом ролике: не тихо под движением, мягкая атака 20 мс, без резких верхов, резкие звуки — мягкой копией',
      'меряется только по звуку ролика — сборка шага 3', 'B', 'sound', ['С34', 'С44', 'С45', 'С46', 'С66'], 'шаг 3', 'перенос'),
    R(66, 'Камера по фото: ≤ 6 % за план, ≤ 8 %/с, стоп на детали ≥ 0,6 с; соседние фото — разные движения; одно главное движение',
      'музейная камера; четыре реализации слить в одну', 'A', 'board', ['С9', 'С10', 'С13'], 'шаг 3', 'перенос'),
    R(67, 'Видимая смена на экране не реже 1,5 с — интересно без голоса', 'главное правило Нарека 16.12', 'A', 'board',
      ['С32', 'С3'], 'шаг 3', 'перенос'),
]
OLD_DROPPED = {  # снятые правила: старый номер → причина
    'С21': 'пауза ≥ 1,0 с перед последней мыслью — против решения Нарека 19.12 «никакой искусственной тишины»; осталось П36',
    'ПРАВИЛО №0': '«первая секунда — вопрос» (SKILL) — против правила 10.12 и урока 460; осталось П2',
    'ПРАВИЛО M2': '«голос по фразам» (SKILL, 11.12) — урок Конд v2→v3: голос одним куском',
    'С11': 'один вид перехода на ролик — снят советником 19.12: пары главнее; осталось «переход ≤ 0,8 с» (П65)',
    'С12': 'затемнение одно на ролик — снят советником 19.12 вместе с С11',
    'С36': 'развязка ≥ 60 % — снят советником 19.12; осталось S7 55–65 % (П7)',
    'С27': 'новизна по 7 осям — снят советником 19.12; новое только через входную дверь (П50)',
    'С29': 'старые раскладки Remotion v1 — снят советником 19.12',
    'С30': 'раскладка не как у двух прошлых — снят советником 19.12',
    'С33': 'гейт новизны moves.py — снят советником 19.12; новое только через входную дверь (П50)',
    'С42': 'подложка иконки-героя — вставные значки запрещены (советник 19.12, П40)',
}
OLD_WAITING = {  # не перенесено: решение советника или следующий шаг; старый гейт остаётся в замороженном движке
    'С2': 'суть к 3 с без звука — Gemini-зритель шага 3',
    'С4': 'длины планов «быстро — медленно — быстро» — в доске пока только 2–6 с (П23); перенос на шаге 3',
    'С5': 'резать в конце мысли голоса — сборка шага 3',
    'С7': 'архивное фото «голым» ≤ 2 с — сборка шага 3 (П22 мерит только долю фото)',
    'С8': 'самый важный кадр — самый длинный — Gemini-зритель шага 3',
    'С22': 'длины фраз чередуются — S1 мерит только потолок 9 слов; вопрос Duet A',
    'С23': 'разные концы фраз (։ … — ՞) — голос, Duet A',
    'С24': '«՞» над ударной гласной — голос, Duet A',
    'С39': 'появление элемента kit 0,37–0,60 с — движок шага 3',
    'С56': 'безопасное окно платформ — шаг 3 (зоны интерфейса)',
    'С62': 'финал плашками ≥ 7:1, ≥ 1,5 с, chka.am один раз — часть в П33, остальное шаг 3',
    'С65': 'плавность «как на айфоне» — движок шага 3',
    'С67': 'плавность «как на айфоне» — движок шага 3',
    'С68': 'первые 3 секунды (гипотеза) — Gemini-зритель шага 3',
    'С70': 'окно смысла (look_ac) — стиль-токены шага 2 или движок шага 3',
}
OLD_IDS = ['С%d' % i for i in list(range(1, 47)) + list(range(56, 72))] + ['S%d' % i for i in range(1, 14)] + ['G%d' % i for i in range(1, 17)] + ['FX%d' % i for i in range(1, 10)]
CONTRADICTIONS = [  # решения советника 19.12 21:20 по «ВОПРОС для советника — КНИГА ПРАВИЛ»
    'Паузы: С21 не возвращать; пауза только из текста, ≤ 1,5 с (П36), вставленной тишины нет.',
    'Поворот 55–65 % (S7, П7); С36 снят.',
    'Переходы по парам «откуда → куда» главнее; С11 и С12 сняты, осталось «переход ≤ 0,8 с» (П65).',
    'Новизна только через входную дверь (П50); С27, С33, С29, С30 сняты.',
    'Длина ролика 20–35 с (П46), голос — по S10 (П10).',
    'Выход 60 к/с; рисованное шагает 12 раз в секунду, камера и фото плавно (П41, токены motion).',
    'Вид по умолчанию — стиль студии (токены); «Галерея», «A + C», «Галерея 3D» — в архив.',
    'Бумага #F3EAD8 и тёмно-сепийная тушь — один токен (style/tokens.ts).',
    'Темп: событие ≤ 0,3 с в начале сцены (П24), средний план 2–3 с (П39); SKILL §0б и §0в сняты.',
    'Иконки только рисуются на сцене; вставные значки запрещены (П40).',
    'Номера G станка сайта остаются у сайта; в студии только П.',
    'Пороги −14 LUFS ±1 LU (П42), ролик 20–35 с (П46), ≤ 5 кандидатов в день (П50) — приняты.',
    'SKILL chka-motion — короткая выжимка и ссылка на эту книгу; старый текст — в docs/archive.',
    'Нарек 20.12 01:20 (главнее прошлых): «12 поз в секунду» отменено — всё движение каждый кадр (П41); «≤ 9 слов» снято, ясность выше краткости (П15); '
    'подписей авторов в кадре нет (П25); субтитры — верхний слой (П73); движение по линейке рилсов Нарека (П72); переходы 0,3–0,5 с с инерцией (П65).',
]


GATES = {}


def gate(name):
    def w(f):
        GATES[name] = f
        return f
    return w


def by_gate():
    return {r['gate']: r for r in RULES}


# ---------------------------------------------------------------- этапы
def run_story(d):
    """studio_story.check → [(П, уровень, текст)]."""
    sys.path.insert(0, os.path.join(REPO, 'tools'))
    import studio_story
    _, red, yel = studio_story.check(d)
    g = by_gate()
    out = []
    for lvl, msgs in (('red', red), ('yellow', yel)):
        for m in msgs:
            k = re.match(r'(S\d+):', m)
            r = g.get(k.group(1)) if k else None
            if r and r['status'] != 'действует':
                continue                      # правило снято (П1 «≤ 9 слов», Нарек 20.12) — сообщение Duet A больше не красное
            out.append(((r or {}).get('id', 'П?'), lvl, m))
    return out


def run_board(d):
    b = os.path.join(d, 'board.json')
    if not os.path.isfile(b):
        return []
    p = subprocess.run(['node', BOARD_CHECK, b, '--json'], capture_output=True, text=True, cwd=REPO)
    try:
        res = json.loads(p.stdout)
    except ValueError:
        return [('П?', 'red', 'board_check не дал ответа: ' + (p.stdout + p.stderr).strip()[-300:])]
    g = by_gate()
    return [((g.get(x['g']) or {}).get('id', 'П?'), x['lvl'], '%s: %s' % (x['g'], x['msg'])) for x in res]


@gate('motto')
def g_motto(d, words=None, **_):
    if not os.path.isfile(os.path.join(d, 'story.json')):   # ролик «повтора» без раскладки: девиз — последняя фраза голоса
        if not words or not os.path.isfile(words):
            return None
        ph = [p.get('text', '') for p in json.load(open(words, encoding='utf-8')).get('phrases') or []]
        n = lambda t: re.sub(r'[\s։.:!—…,]+', ' ', t or '').strip()
        return [] if ph and n(ph[-1]) == n(MOTTO) else ['последняя фраза голоса — не «%s»' % MOTTO]
    st = json.load(open(os.path.join(d, 'story.json'), encoding='utf-8'))
    B = st.get('beats', [])
    norm = lambda t: re.sub(r'[\s։.:!—…]+', ' ', t or '').strip()
    hits = [b for b in B if norm(MOTTO) in norm(b.get('hy'))]
    out = []
    if not B or norm(B[-1].get('hy')) != norm(MOTTO):
        out.append('последняя фраза голоса — не «%s»' % MOTTO)
    if len(hits) != 1:
        out.append('девиз в голосе %d раз (нужно ровно 1)' % len(hits))
    return out


def words_of(path):
    with open(path, encoding='utf-8') as fh:
        w = json.load(fh)
    return w.get('words', w) if isinstance(w, dict) else w


@gate('voice_gaps')
def g_gaps(d, words=None, **_):
    if not words:
        return None
    W = words_of(words)
    return ['пауза %.2f с после «%s» (%.2f с) > %.1f с' % (b['start'] - a['end'], a['w'], a['end'], GAP_MAX)
            for a, b in zip(W, W[1:]) if b['start'] - a['end'] > GAP_MAX + 1e-9]


@gate('voice_cps')
def g_cps(d, words=None, **_):
    if not words:
        return None
    W = words_of(words)
    talk = sum(max(0.0, x['end'] - x['start']) for x in W)
    chars = sum(len(re.findall(r'\w', x['w'])) for x in W)
    cps = chars / talk if talk > 0 else 0
    return ['речь %.1f знака/с > %.0f' % (cps, CPS_MAX)] if cps > CPS_MAX else []


@gate('voice_start')
def g_start(d, words=None, **_):
    if not words:
        return None
    W = words_of(words)
    if not W:
        return ['в words.json нет слов']
    out = []
    if W[0]['start'] > VOICE_IN + 1e-9:
        out.append('голос входит на %.2f с > %.1f с' % (W[0]['start'], VOICE_IN))
    ends = [i for i, x in enumerate(W[:-1]) if x['w'].rstrip()[-1:] in PHRASE_END]
    if ends and W[ends[0] + 1]['start'] > STAKE_AT + 1e-9:
        out.append('вторая фраза начинается на %.2f с > %.1f с' % (W[ends[0] + 1]['start'], STAKE_AT))
    return out


REMOTION = os.path.join(REPO, 'content', 'remotion', 'src')


def style_json():
    src = open(os.path.join(REMOTION, 'style', 'tokens.ts'), encoding='utf-8').read()
    return json.loads(src[src.index('// STYLE:begin') + 14:src.index('// STYLE:end')])


def _rgba(c):
    c = c.strip()
    m = re.fullmatch(r'#([0-9a-fA-F]{3}|[0-9a-fA-F]{6})', c)
    if m:
        h = m.group(1)
        h = ''.join(x * 2 for x in h) if len(h) == 3 else h
        return [int(h[i:i + 2], 16) for i in (0, 2, 4)] + [1.0]
    m = re.fullmatch(r'rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*(?:,\s*([\d.]+))?\s*\)', c)
    if m:
        return [int(m.group(i)) for i in (1, 2, 3)] + [float(m.group(4) or 1)]
    raise ValueError(c)


def contrast(fg, bg):
    """WCAG: цвет fg (с прозрачностью) поверх непрозрачного bg."""
    f, b = _rgba(fg), _rgba(bg)
    mix = [f[i] * f[3] + b[i] * (1 - f[3]) for i in range(3)]
    lin = lambda c: (c / 255 / 12.92) if c / 255 <= 0.04045 else ((c / 255 + 0.055) / 1.055) ** 2.4
    L = lambda c: 0.2126 * lin(c[0]) + 0.7152 * lin(c[1]) + 0.0722 * lin(c[2])
    a, z = sorted((L(mix), L(b)), reverse=True)
    return (a + 0.05) / (z + 0.05)


COLOR_RE = re.compile(r"#[0-9a-fA-F]{6}\b|#[0-9a-fA-F]{3}\b|rgba?\([^)]*\)")


def _norm(c):
    try:
        return tuple(round(x, 3) for x in _rgba(c))
    except ValueError:
        return c


@gate('style_tokens')
def g_style(d=None, **_):
    S = style_json()
    out = []
    for name, need in S['contrast'].items():
        for bg in ('paper', 'paper2'):
            k = contrast(S['color'][name], S['color'][bg])
            if k < need - 1e-9:
                out.append('%s к %s %.2f:1 < %.1f:1' % (name, bg, k, need))
    allowed = {_norm(v) for v in list(S['color'].values()) + list(S['tech'].values())}
    for f in sorted(glob.glob(os.path.join(REMOTION, 'scenes', '*.*'))):
        if not f.endswith(('.ts', '.tsx', '.mjs', '.js')):
            continue
        for i, line in enumerate(open(f, encoding='utf-8'), 1):
            for c in COLOR_RE.findall(line):
                if _norm(c) not in allowed:
                    out.append('%s:%d: цвет %s не из style/tokens.ts' % (os.path.relpath(f, REPO), i, c))
    return out


def _node_json(script, board):
    p = subprocess.run(['node', script, board, '--json'], capture_output=True, text=True, cwd=REPO)
    try:
        return json.loads(p.stdout)
    except ValueError:
        return {'bad': ['%s не дал ответа: %s' % (os.path.basename(script), (p.stdout + p.stderr).strip()[-300:])]}


@gate('transitions')
def g_trans(d, **_):
    b = os.path.join(d, 'board.json')
    return _node_json(os.path.join(REMOTION, 'transitions', 'pairs.mjs'), b)['bad'] if os.path.isfile(b) else None


@gate('sound_plan')
def g_sound(d, **_):
    b = os.path.join(d, 'board.json')
    return _node_json(os.path.join(REMOTION, 'sound', 'plan.mjs'), b)['bad'] if os.path.isfile(b) else None


@gate('pace')
def g_pace(d, **_):
    b = os.path.join(d, 'board.json')
    if not os.path.isfile(b):
        return None
    sc = json.load(open(b, encoding='utf-8')).get('scenes', [])
    if not sc:
        return []
    m = sum(x.get('dur', 0) for x in sc) / len(sc)
    return [] if PACE[0] - 1e-9 <= m <= PACE[1] + 1e-9 else ['средняя сцена %.2f с вне %g–%g с' % (m, *PACE)]


ICON_PKGS = ('lucide', '@tabler/icons', '@phosphor-icons', 'react-useanimations', 'lottie', '@remotion/lottie')


@gate('icons')
def g_icons(d=None, **_):
    out = []
    for f in sorted(glob.glob(os.path.join(REMOTION, 'scenes', '*.*'))):
        for i, line in enumerate(open(f, encoding='utf-8'), 1):
            m = re.search(r"""(?:from|import|require\()\s*['"]([^'"]+)['"]""", line)
            if m and m.group(1).startswith(ICON_PKGS):
                out.append('%s:%d: вставной значок из %s — значки только рисуются (П40)' % (os.path.relpath(f, REPO), i, m.group(1)))
    return out


@gate('fps')
def g_fps(d, mp4=None, **_):
    S = style_json()['motion']
    out = []
    b = os.path.join(d, 'board.json')
    if os.path.isfile(b):
        fps = json.load(open(b, encoding='utf-8')).get('fps')
        if fps != S['fps']:
            out.append('доска: fps %s, нужно %d' % (fps, S['fps']))
    if S['twosFps'] != S['fps']:
        out.append('токены: рисованное %d поз/с при %d к/с — всё движение должно идти каждый кадр' % (S['twosFps'], S['fps']))
    for f in sorted(glob.glob(os.path.join(REMOTION, 'scenes', '*.ts*'))):
        for i, line in enumerate(open(f, encoding='utf-8'), 1):
            if re.search(r'\btwos\(|posterize|Math\.floor\([^)]*twosFps', line) and not re.match(r'\s*(//|export const twos)', line):
                out.append('%s:%d: шаг «на двойках» — движение должно идти каждый кадр' % (os.path.relpath(f, REPO), i))
    if mp4:
        f = media(mp4)[0]['fps']
        if abs(f - S['fps']) > 0.01:
            out.append('ролик %.2f к/с, нужно %d' % (f, S['fps']))
    return out


LEAD = (0.1, 0.2)                 # П70: графика раньше своего слова на 0,1–0,2 с


@gate('lead')
def g_lead(d, words=None, **_):
    """По shots.json (раскадровка по голосу Duet A): событие, привязанное к слову, — на 0,1–0,2 с раньше слова (±1 кадр)."""
    f = os.path.join(d, 'shots.json')
    if not os.path.isfile(f):
        return None
    sh = json.load(open(f, encoding='utf-8'))
    tol = 1.0 / (sh.get('fps') or style_json()['motion']['fps']) + 1e-6
    ok = lambda lead: LEAD[0] - tol <= lead <= LEAD[1] + tol
    out = []
    if not ok(sh.get('lead', 0.1)):
        out.append('склейка раньше слова на %.2f с, нужно %g–%g с' % (sh.get('lead', 0.1), *LEAD))
    for s in sh.get('shots', []):
        for k, v in (s.get('at') or {}).items():
            if isinstance(v, dict) and 'word' in v and not v.get('follow'):   # follow: true — продолжение после слова (подчёркивание)
                if sh.get('ahead') is not None:    # storyboard.mjs (A-СТ3.2): событие = начало слова + plus − ahead
                    lead = sh['ahead'] - v.get('plus', 0.0)
                else:                               # без ahead: событие = начало слова + plus (по умолчанию −0,04)
                    lead = -(v.get('plus', -0.04))
                if not ok(lead):
                    out.append('%s.%s («%s»): графика %s слова на %.2f с, нужно раньше на %g–%g с' % (
                        s.get('id'), k, v.get('say', v['word']), 'раньше' if lead > 0 else 'позже', abs(lead), *LEAD))
    return out


def _ffmpeg_log(mp4, vf):
    p = subprocess.run(['ffmpeg', '-nostats', '-hide_banner', '-i', mp4, '-vf', vf, '-an', '-f', 'null', '-'], capture_output=True, text=True)
    return p.stderr


@gate('mp4_freeze')
def g_freeze(d, mp4=None, **_):
    if not mp4:
        return None
    log = _ffmpeg_log(mp4, 'freezedetect=n=-50dB:d=0.5')
    st = [float(x) for x in re.findall(r'freeze_start: ([\d.]+)', log)]
    du = [float(x) for x in re.findall(r'freeze_duration: ([\d.]+)', log)]
    return ['кадр стоит с %.2f с%s' % (a, ' %.2f с' % b if b else ' до конца') for a, b in zip(st, du + [None] * (len(st) - len(du)))]


@gate('mp4_black')
def g_black(d, mp4=None, **_):
    if not mp4:
        return None
    fps = media(mp4)[0]['fps'] or 60
    log = _ffmpeg_log(mp4, 'blackdetect=d=%.4f:pic_th=0.98:pix_th=0.10' % (1.0 / fps))
    return ['чёрный кадр %s–%s с' % (a, b) for a, b in re.findall(r'black_start:([\d.]+) black_end:([\d.]+)', log)]


def empty_series(mp4, fps=10):
    """Доля окна смысла, занятая картинкой: окно в клетках ≈24 px кадра 1080, клетка «картинка», если её средняя яркость
    отличается от фона кадра (самой частой яркости) больше чем на 22. Тонкий текст и линии почти не меняют среднюю клетки.
    Калибровка 20.12: рилсы narek-1/narek-2 и образец t2 проходят; A-POVTOR (v1) краснеет на пустом плане 16,0–17,2 с."""
    import numpy as np
    info = ffprobe(mp4)
    w = 270
    h = int(round(info['h'] * w / info['w'] / 2)) * 2
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', mp4, '-vf', 'fps=%d,scale=%d:%d:flags=area,format=gray' % (fps, w, h),
                          '-f', 'rawvideo', '-'], capture_output=True).stdout
    F = np.frombuffer(raw, np.uint8)
    F = F[:F.size // (w * h) * w * h].reshape(-1, h, w)
    x0, x1, y0, y1 = [int(round(v)) for v in (SAFE_WIN[0] / 1080 * w, SAFE_WIN[1] / 1080 * w, SAFE_WIN[2] / 1920 * h, SAFE_WIN[3] / 1920 * h)]
    out = []
    for f in F:
        r = f[y0:y1, x0:x1].astype(np.float32)
        cw, ch = r.shape[1] // 6, r.shape[0] // 6
        c = r[:ch * 6, :cw * 6].reshape(ch, 6, cw, 6).mean(axis=(1, 3))
        hist = np.bincount(np.clip(c, 0, 255).astype(int).ravel() // 8, minlength=32)
        bg = (np.argmax(hist) + 0.5) * 8
        out.append(float((np.abs(c - bg) > 22).mean()))
    return out, fps, info['dur']


@gate('mp4_empty')
def g_empty(d, mp4=None, **_):
    if not mp4:
        return None
    v, fps, dur = empty_series(mp4)
    out, i = [], 0
    end = int((dur - EMPTY_TAIL) * fps)
    while i < min(len(v), end):
        if v[i] < EMPTY_MIN:
            j = i
            while j + 1 < min(len(v), end) and v[j + 1] < EMPTY_MIN:
                j += 1
            if (j - i + 1) / fps >= EMPTY_SEC:
                out.append('пустой кадр %.1f–%.1f с: картинка занимает %.1f %% окна смысла (нужно ≥ %.0f %%)'
                           % (i / fps, (j + 1) / fps, 100 * max(v[i:j + 1]), 100 * EMPTY_MIN))
            i = j + 1
        else:
            i += 1
    return out


def safe_window_svg(text):
    """П74 по кадру SVG: каждый <text> и каждый элемент с data-important="1" стоит внутри окна смысла.
    Берутся x/y (и width/height, если есть) в координатах viewBox, приведённых к 1080×1920."""
    import xml.etree.ElementTree as ET
    root = ET.fromstring(text)
    vb = [float(x) for x in (root.get('viewBox') or '0 0 1080 1920').replace(',', ' ').split()]
    sx, sy = 1080 / vb[2], 1920 / vb[3]
    x0, x1, y0, y1 = SAFE_WIN
    num = lambda v: float(re.match(r'-?[\d.]+', v).group(0)) if v and re.match(r'-?[\d.]+', v) else None
    out = []
    for e in root.iter():
        tag = e.tag.split('}')[-1]
        if tag != 'text' and e.get('data-important') != '1':
            continue
        x, y = num(e.get('x')), num(e.get('y'))
        if x is None or y is None:
            continue
        w, h = num(e.get('width')) or 0, num(e.get('height')) or 0
        bx0, by0, bx1, by1 = (x - vb[0]) * sx, (y - vb[1]) * sy, (x + w - vb[0]) * sx, (y + h - vb[1]) * sy
        if bx0 < x0 or bx1 > x1 or by0 < y0 or by1 > y1:
            label = (''.join(e.itertext()).strip()[:24] or e.get('id') or tag)
            out.append('«%s» в %.0f,%.0f–%.0f,%.0f — вне окна смысла x %d–%d, y %d–%d' % (label, bx0, by0, bx1, by1, x0, x1, y0, y1))
    return out


@gate('safe_window')
def g_safe(d, **_):
    name = os.path.basename(os.path.normpath(d))
    dirs = [os.path.join(d, 'svg'), os.path.join(REPO, 'content', 'out', 'studio', name, 'svg')]
    files = [f for dd in dirs if os.path.isdir(dd) for f in sorted(glob.glob(os.path.join(dd, '*.svg')))]
    if not files:
        return None
    out = []
    for f in files:
        out += ['%s: %s' % (os.path.basename(f), m) for m in safe_window_svg(open(f, encoding='utf-8').read())]
    return out[:20]


@gate('ruler')
def g_ruler(d, mp4=None, **_):
    if not mp4:
        return None
    sys.path.insert(0, os.path.join(REPO, 'tools'))
    import studio_ruler
    rep = studio_ruler.compare(mp4)
    return ['%s: %s, нужно %s (рилсы Нарека: %s)' % (r['name'], r['ours'], r['need'], ' / '.join(map(str, r['refs'])))
            for r in rep['rows'] if not r['ok']]


def subs_top_svg(text):
    """В кадре SVG группа субтитров (data-layer="subs") — последний видимый элемент: после неё ничего не рисуется."""
    import xml.etree.ElementTree as ET
    root = ET.fromstring(text)
    kids = [k for k in list(root) if not k.tag.endswith(('defs', 'title', 'desc', 'style', 'clipPath', 'mask'))]
    idx = [i for i, k in enumerate(kids) if k.get('data-layer') == 'subs']
    if not idx:
        hits = [e for e in root.iter() if e.get('data-layer') == 'subs']
        if not hits:
            return None
        return ['группа субтитров вложена внутрь другой группы — она должна быть прямо в корне кадра и последней']
    after = kids[idx[-1] + 1:]
    return ['поверх субтитров нарисовано: %s' % ', '.join(sorted({k.tag.split('}')[-1] for k in after}))] if after else []


@gate('subs_top')
def g_subs(d, **_):
    """Кадры SVG из листа/черновика Duet A (папка svg/ рядом с board.json или content/out/studio/ИМЯ/svg)."""
    name = os.path.basename(os.path.normpath(d))
    dirs = [os.path.join(d, 'svg'), os.path.join(REPO, 'content', 'out', 'studio', name, 'svg')]
    files = [f for dd in dirs if os.path.isdir(dd) for f in sorted(glob.glob(os.path.join(dd, '*.svg')))]
    if not files:
        return None
    out, seen = [], 0
    for f in files:
        r = subs_top_svg(open(f, encoding='utf-8').read())
        if r is None:
            continue
        seen += 1
        out += ['%s: %s' % (os.path.basename(f), m) for m in r]
    if not seen:
        out.append('в кадрах нет группы субтитров с data-layer="subs" — гейт не может проверить верхний слой')
    return out[:20]


def ffprobe(mp4):
    p = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height,r_frame_rate:format=duration',
                        '-of', 'json', mp4], capture_output=True, text=True)
    j = json.loads(p.stdout or '{}')
    s = (j.get('streams') or [{}])[0]
    num, den = (s.get('r_frame_rate') or '30/1').split('/')
    return {'w': s.get('width'), 'h': s.get('height'), 'fps': float(num) / float(den or 1), 'dur': float((j.get('format') or {}).get('duration') or 0)}


def ebur128(mp4):
    p = subprocess.run(['ffmpeg', '-nostats', '-hide_banner', '-i', mp4, '-filter_complex', 'ebur128=peak=true', '-f', 'null', '-'],
                       capture_output=True, text=True)
    t = p.stderr[p.stderr.rfind('Summary:'):]
    f = lambda k: float(re.search(k + r':\s+(-?[\d.]+|-inf)', t).group(1).replace('-inf', '-200')) if re.search(k + r':\s+(-?[\d.]+|-inf)', t) else None
    return {'I': f('I'), 'LRA': f('LRA'), 'TP': f('Peak')}


_cache = {}


def media(mp4):
    if mp4 not in _cache:
        _cache[mp4] = (ffprobe(mp4), ebur128(mp4))
    return _cache[mp4]


@gate('mp4_loud')
def g_loud(d, mp4=None, **_):
    if not mp4:
        return None
    m = media(mp4)[1]
    out = []
    if m['I'] is None or abs(m['I'] - LUFS) > LUFS_TOL:
        out.append('громкость %s LUFS (нужно %.0f ±%.0f)' % (m['I'], LUFS, LUFS_TOL))
    if m['TP'] is not None and m['TP'] > TRUE_PEAK:
        out.append('пик %.1f dBTP > %.0f' % (m['TP'], TRUE_PEAK))
    return out


@gate('mp4_lra')
def g_lra(d, mp4=None, **_):
    if not mp4:
        return None
    m = media(mp4)[1]
    return ['LRA %.1f LU > %.0f' % (m['LRA'], LRA_MAX)] if m['LRA'] is not None and m['LRA'] > LRA_MAX else []


@gate('mp4_silence')
def g_silence(d, mp4=None, **_):
    if not mp4:
        return None
    fps = media(mp4)[0]['fps'] or 30
    p = subprocess.run(['ffmpeg', '-nostats', '-hide_banner', '-i', mp4, '-af', 'silencedetect=n=%gdB:d=%.4f' % (SILENCE_DB, SILENCE_FRAMES / fps),
                        '-f', 'null', '-'], capture_output=True, text=True)
    st = re.findall(r'silence_start: (-?[\d.]+)', p.stderr)
    return ['цифровая тишина с %.2f с' % float(x) for x in st]


@gate('mp4_size')
def g_size(d, mp4=None, **_):
    if not mp4:
        return None
    v = media(mp4)[0]
    return [] if (v['w'], v['h']) == SIZE else ['кадр %s×%s, нужно %d×%d' % (v['w'], v['h'], *SIZE)]


@gate('mp4_len')
def g_len(d, mp4=None, **_):
    if not mp4:
        return None
    v = media(mp4)[0]
    return [] if LEN[0] - 1e-6 <= v['dur'] <= LEN[1] + 1e-6 else ['длина %.1f с вне %g–%g с' % (v['dur'], *LEN)]


def load_cards():
    C = []
    for f in sorted(glob.glob(os.path.join(CARDS, '*.json'))):
        try:
            C.append((f, json.load(open(f, encoding='utf-8'))))
        except ValueError as e:
            C.append((f, {'_bad': str(e)}))
    return C


@gate('cards')
def g_cards(d=None, **_):
    out, ids, per_day = [], {}, {}
    C = load_cards()
    for f, c in C:
        n = os.path.relpath(f, REPO)
        if '_bad' in c:
            out.append('%s: не JSON (%s)' % (n, c['_bad']))
            continue
        miss = [k for k in CARD_FIELDS if k not in c]
        if miss:
            out.append('%s: нет полей %s' % (n, ', '.join(miss)))
        if c.get('status') not in CARD_STATUS:
            out.append('%s: статус «%s» не из %s' % (n, c.get('status'), ', '.join(CARD_STATUS)))
        if c.get('status') == 'отклонён' and not c.get('reason'):
            out.append('%s: отклонена без причины (reason)' % n)
        if c.get('id') in ids:
            out.append('%s: id %s уже есть в %s' % (n, c.get('id'), ids[c['id']]))
        ids[c.get('id')] = n
        if c.get('status') == 'кандидат':
            k = (c.get('owner'), c.get('date'))
            per_day[k] = per_day.get(k, 0) + 1
    for f, c in C:
        for x in c.get('conflicts', []) or []:
            if x not in ids:
                out.append('%s: конфликт с несуществующей карточкой %s' % (os.path.relpath(f, REPO), x))
    for (own, day), k in sorted(per_day.items(), key=str):
        if k > CARDS_PER_DAY:
            out.append('владелец %s, %s: кандидатов %d > %d в день' % (own, day, k, CARDS_PER_DAY))
    return out


def kit_paths():
    p = subprocess.run(['git', 'ls-files'], capture_output=True, text=True, cwd=REPO)
    found = set()
    for f in p.stdout.splitlines():
        parts = f.split('/')
        for i, x in enumerate(parts):
            if re.search(r'(^|[_-])kit([_.-]|$)', x, re.I) or x.lower() == 'kit':
                found.add('/'.join(parts[:i + 1]).rsplit('.', 1)[0] if i == len(parts) - 1 else '/'.join(parts[:i + 1]))
                break
    return found


@gate('kits')
def g_kits(d=None, **_):
    new = sorted(k for k in kit_paths() if not any(k == z or k.startswith(z + '/') for z in KIT_FROZEN)
                 and not k.startswith(('tools/studio_', 'report/', 'tools/test_')))
    return ['разовая машинка под ролик: %s — новое только карточкой в общий движок' % k for k in new]


# ---------------------------------------------------------------- оценка Нарека 20.12 14:16: свайп, вырезка, пустота, финал
def _gray_frames(mp4, w=135, fps=30):
    import numpy as np
    info = ffprobe(mp4)
    h = int(round(info['h'] * w / info['w'] / 2)) * 2
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', mp4, '-vf', 'fps=%d,scale=%d:%d:flags=area,format=gray' % (fps, w, h),
                          '-f', 'rawvideo', '-'], capture_output=True).stdout
    F = np.frombuffer(raw, np.uint8)
    return F[:F.size // (w * h) * w * h].reshape(-1, h, w).astype(np.float32), fps


def swipe_same_events(mp4):
    """Свайп без смены кадра: короткий всплеск большой разницы кадров, а картинка до и после — та же."""
    import numpy as np
    F, fps = _gray_frames(mp4)
    if len(F) < 4:
        return []
    d = np.abs(np.diff(F, axis=0)).mean(axis=(1, 2))
    out, i = [], 0
    while i < len(d):
        if d[i] > SWIPE_DIFF:
            j = i
            while j + 1 < len(d) and d[j + 1] > SWIPE_DIFF:
                j += 1
            a, b = i - 2, j + 3
            if (j - i + 1) / fps <= SWIPE_MAX and a >= 0 and b < len(F):
                same = float(np.abs(F[a] - F[b]).mean())
                if same < SWIPE_SAME:
                    out.append((i / fps, (j + 1) / fps, same))
            i = j + 1
        else:
            i += 1
    return out


@gate('mp4_swipe_same')
def g_swipe_same(d, mp4=None, **_):
    if not mp4:
        return None
    return ['свайп на одном кадре %.2f–%.2f с: картинка до и после та же (разница %.1f)' % e for e in swipe_same_events(mp4)]


def void_series(mp4, fps=10):
    """Доля окна смысла, которую занимает ровный светлый фон (клетки, близкие к самой частой яркости, и она светлая)."""
    import numpy as np
    info = ffprobe(mp4)
    w = 270
    h = int(round(info['h'] * w / info['w'] / 2)) * 2
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', mp4, '-vf', 'fps=%d,scale=%d:%d:flags=area,format=gray' % (fps, w, h),
                          '-f', 'rawvideo', '-'], capture_output=True).stdout
    F = np.frombuffer(raw, np.uint8)
    F = F[:F.size // (w * h) * w * h].reshape(-1, h, w)
    x0, x1, y0, y1 = [int(round(v)) for v in (SAFE_WIN[0] / 1080 * w, SAFE_WIN[1] / 1080 * w, SAFE_WIN[2] / 1920 * h, SAFE_WIN[3] / 1920 * h)]
    out = []
    for f in F:
        r = f[y0:y1, x0:x1].astype(np.float32)
        cw, ch = r.shape[1] // 6, r.shape[0] // 6
        c = r[:ch * 6, :cw * 6].reshape(ch, 6, cw, 6)
        mean, std = c.mean(axis=(1, 3)), c.std(axis=(1, 3))
        hist = np.bincount(np.clip(mean, 0, 255).astype(int).ravel() // 8, minlength=32)
        bg = (np.argmax(hist) + 0.5) * 8
        flat = (np.abs(mean - bg) <= 10) & (std < 9)
        out.append(float(flat.mean()) if bg >= VOID_LIGHT else 0.0)
    return out, fps, info['dur']


@gate('mp4_void')
def g_void(d, mp4=None, **_):
    if not mp4:
        return None
    v, fps, dur = void_series(mp4)
    out, i, end = [], 0, int((dur - VOID_TAIL) * fps)
    while i < min(len(v), end):
        if v[i] >= VOID_BG:
            j = i
            while j + 1 < min(len(v), end) and v[j + 1] >= VOID_BG:
                j += 1
            if (j - i + 1) / fps >= VOID_SEC:
                out.append('предмет в пустоте %.1f–%.1f с: ровный светлый фон — %.0f %% окна (нужно < %.0f %%): дайте фактуру, тень, окружение'
                           % (i / fps, (j + 1) / fps, 100 * min(v[i:j + 1]), 100 * VOID_BG))
            i = j + 1
        else:
            i += 1
    return out


@gate('cut_edges')
def g_cut_edges(d, **_):
    import numpy as np
    from PIL import Image
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import cutout
    name = os.path.basename(os.path.normpath(d))
    dirs = [os.path.join(d, 'cut'), os.path.join(REPO, 'content', 'out', 'studio', name, 'cut')]
    files = [f for dd in dirs if os.path.isdir(dd) for f in sorted(glob.glob(os.path.join(dd, '*.png')))]
    if not files:
        return None
    out = []
    for f in files:
        im = Image.open(f)
        if im.mode != 'RGBA':
            continue
        sc = cutout.edge_score(np.asarray(im)[..., 3])
        if sc > cutout.EDGE_MAX:
            out.append('%s: край кривой (%.3f > %.2f) — показать фото целиком' % (os.path.basename(f), sc, cutout.EDGE_MAX))
    return out


def _trigrams(s):
    s = re.sub(r'[^\w ]', '', s.lower())
    s = re.sub(r'\s+', ' ', s).strip()
    return {s[i:i + 3] for i in range(max(0, len(s) - 2))}


def final_formula(s):
    w = re.sub(r'[^\w ]', ' ', s.lower()).split()
    return (tuple(w[:2]), 'թե' in w)


def final_similar(a, b):
    ta, tb = _trigrams(a), _trigrams(b)
    j = len(ta & tb) / max(1, len(ta | tb))
    fa, fb = final_formula(a), final_formula(b)
    same = fa[1] and fb[1] or (fa[0] == fb[0] and len(fa[0]) == 2)
    return j, bool(same)


def final_of(words_json):
    ph = json.load(open(words_json, encoding='utf-8')).get('phrases') or []
    texts = [p.get('text', '') for p in ph if p.get('text')]
    if not texts:
        return None
    if 'Չկա' in texts[-1] and len(texts) > 1:   # девиз — не финал
        return texts[-2]
    return texts[-1]


@gate('final_repeat')
def g_final_repeat(d, words=None, **_):
    if not words or not os.path.isfile(words):
        return None
    fin = final_of(words)
    if not fin:
        return None
    path = os.path.join(REPO, 'content', 'studio', 'finals.json')
    prev = json.load(open(path, encoding='utf-8'))['finals'][-5:] if os.path.isfile(path) else []
    out = []
    for p in prev:
        txt = p.get('final') or p.get('text') or ''   # Студия 2.0: один реестр finals.json (поле final, как у R14-4)
        if not txt or txt.strip() == fin.strip():
            continue
        j, same = final_similar(fin, txt)
        if j >= FINAL_SIM or same:
            out.append('финал похож на «%s» (%s): %s' % (p['video'], 'та же формула' if same else 'похожесть %.2f' % j, txt))
    return out


@gate('story_frame')
def g_story_frame(d, words=None, **_):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import story_log
    return story_log.check_frame(story_log.entry(d, words))


@gate('final_type')
def g_final_type(d, words=None, **_):
    if not words or not os.path.isfile(words):
        return None
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import story_log
    return story_log.check_final(story_log.entry(d, words))


@gate('first_type')
def g_first_type(d, words=None, **_):
    if not words or not os.path.isfile(words):
        return None
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import story_log
    return story_log.check_first(story_log.entry(d, words))


# ---------------------------------------------------------------- проверка ролика
def check(d, mp4=None, words=None):
    res = run_story(d) if os.path.isfile(os.path.join(d, 'story.json')) else []
    res += run_board(d)
    for r in RULES:
        f = GATES.get(r['gate'])
        if not f or r['status'] != 'действует':   # гейты S… и G… уже прошли через run_story и run_board
            continue
        probs = f(d, mp4=mp4, words=words)
        if probs is None:
            res.append((r['id'], 'skip', 'нет %s — гейт не проверялся' % ('shots.json' if r['gate'] == 'lead' else 'кадров SVG' if r['gate'] in ('subs_top', 'safe_window') else
                                                                         {'mp4': 'mp4', 'voice': 'words.json'}.get(r['stage'], 'board.json'))))
            continue
        res += [(r['id'], 'red', p) for p in probs]
    return res


# ---------------------------------------------------------------- книга
def table():
    L = ['| № | Правило | Почему | Владелец | Этап | Гейт | Статус | Было |', '|---|---|---|---|---|---|---|---|']
    for r in sorted(RULES, key=lambda r: int(r['id'][1:])):
        L.append('| %s | %s | %s | %s | %s | %s | %s | %s |' % (r['id'], r['text'], r['why'], r['owner'], r['stage'], r['gate'], r['status'],
                                                                ', '.join(r['old'])))
    L += ['', '**Снято** (старый номер → почему):', '']
    L += ['- %s — %s' % (k, v) for k, v in OLD_DROPPED.items()]
    L += ['', '**Ждёт** (не перенесено; старый гейт живёт в замороженном движке, пока его не перенесут):', '']
    L += ['- %s — %s' % (k, v) for k, v in OLD_WAITING.items()]
    L += ['', '**Решения советника (19.12 21:20):**', '']
    L += ['%d. %s' % (i, c) for i, c in enumerate(CONTRADICTIONS, 1)]
    return '\n'.join(L)


def book_text(old):
    a, b = old.find(START), old.find(END)
    if a < 0 or b < 0:
        raise SystemExit('в %s нет меток %s … %s' % (BOOK, START, END))
    return old[:a + len(START)] + '\n' + table() + '\n' + old[b:]


def foreign_gate(g):
    """Есть ли гейт S… в studio_story.py или G… в board_check.mjs (по тексту сообщения)."""
    if g.startswith('S'):
        src, pat = os.path.join(REPO, 'tools', 'studio_story.py'), r'["\']%s: ' % g
    elif g.startswith('FX'):   # Студия 2.0: гейты приёмов Duet A — в grammar.mjs рядом с board_check.mjs
        src, pat = os.path.join(os.path.dirname(BOARD_CHECK), 'grammar.mjs'), r"'%s'," % g
    else:
        src, pat = BOARD_CHECK, r"'%s'," % g
    return os.path.isfile(src) and re.search(pat, open(src, encoding='utf-8').read()) is not None


def rules_check():
    out = []
    ids = [r['id'] for r in RULES]
    out += ['номер %s дважды' % x for x in sorted(set(ids)) if ids.count(x) > 1]
    olds = {}
    for r in RULES:
        if r['status'] == 'действует' and r['gate'] not in GATES and r['gate'] not in ('глазом',) and not re.fullmatch(r'(?:[SG]|FX)\d+', r['gate']):
            out.append('%s действует, но гейта %s нет' % (r['id'], r['gate']))
        if re.fullmatch(r'(?:[SG]|FX)\d+', r['gate']) and not foreign_gate(r['gate']):
            out.append('%s ссылается на %s, а у Duet A такого гейта нет' % (r['id'], r['gate']))
        for o in r['old']:
            if o.startswith(('С', 'S', 'G')) and not o.endswith('(снято)') and r['status'] == 'действует':
                olds.setdefault(o, []).append(r['id'])
    # старый номер у двух действующих правил — допустимо, только если правило разделили (явно в why не пишем) → считаем дублем
    out += ['старый %s сразу в %s — дубль, слить' % (o, ', '.join(v)) for o, v in sorted(olds.items()) if len(v) > 1 and o.startswith(('S', 'G'))]
    for o in OLD_DROPPED:
        live = [r['id'] for r in RULES if o in r['old'] and r['status'] == 'действует']
        if live:
            out.append('%s снято, но держится в %s' % (o, ', '.join(live)))
    placed = {o.split(' ')[0] for r in RULES for o in r['old']} | set(OLD_DROPPED) | set(OLD_WAITING)
    out += ['старое правило %s никуда не перенесено (П…, снято или ждёт)' % o for o in OLD_IDS if o not in placed]
    out += ['%s и ждёт, и в П' % o for o in OLD_WAITING if any(o in r['old'] for r in RULES)]
    if not os.path.isfile(BOOK):
        out.append('нет %s' % BOOK)
    else:
        old = open(BOOK, encoding='utf-8').read()
        if book_text(old) != old:
            out.append('таблица в docs/STUDIO-RULES.md не совпадает с RULES — python3 tools/studio_gates.py book --write')
    return out


def main(argv):
    if not argv or argv[0] in ('-h', '--help'):
        print(__doc__)
        return 0
    cmd, rest = argv[0], argv[1:]
    opt = {rest[i][2:]: rest[i + 1] for i in range(len(rest) - 1) if rest[i].startswith('--') and not rest[i + 1].startswith('--')}
    if cmd == 'rules':
        probs = rules_check()
        print('\n'.join('КРАСНЫЙ ' + p for p in probs) if probs else 'книга = гейты: %d правил, %d действуют' % (
            len(RULES), sum(r['status'] == 'действует' for r in RULES)))
        return 1 if probs else 0
    if cmd == 'book':
        old = open(BOOK, encoding='utf-8').read()
        new = book_text(old)
        if '--write' in rest:
            open(BOOK, 'w', encoding='utf-8').write(new)
            print('записано: %s' % os.path.relpath(BOOK, REPO))
        else:
            print(table())
        return 0
    if cmd == 'version':
        ch = os.path.join(REPO, 'docs', 'STUDIO-CHANGELOG.md')
        m = re.search(r'^## (studio-v[\d.]+)', open(ch, encoding='utf-8').read(), re.M) if os.path.isfile(ch) else None
        v = m.group(1) if m else None
        tag = subprocess.run(['git', 'rev-parse', '-q', '--verify', 'refs/tags/%s' % v], capture_output=True, text=True, cwd=REPO).stdout.strip() if v else ''
        head = subprocess.run(['git', 'rev-parse', 'HEAD'], capture_output=True, text=True, cwd=REPO).stdout.strip()
        tagc = subprocess.run(['git', 'rev-parse', '%s^{commit}' % v], capture_output=True, text=True, cwd=REPO).stdout.strip() if tag else ''
        print('студия %s, стиль %s, правил %d (действуют %d); метка git: %s' % (v, style_json().get('version'), len(RULES),
              sum(r['status'] == 'действует' for r in RULES), 'нет' if not tag else ('на HEAD' if tagc == head else 'на ' + tagc[:7] + ', после неё есть правки')))
        return 0 if v else 1
    if cmd == 'map':
        k = rest[0] if rest else ''
        hit = [r for r in RULES if any(o.split(' ')[0] == k for o in r['old'])]
        for r in hit:
            print('%s → %s (%s): %s' % (k, r['id'], r['status'], r['text']))
        if k in OLD_DROPPED:
            print('%s снято: %s' % (k, OLD_DROPPED[k]))
        if not hit and k not in OLD_DROPPED:
            print('%s: %s' % (k, ('ждёт: ' + OLD_WAITING[k]) if k in OLD_WAITING else 'не найдено'))
        return 0
    if cmd == 'check':
        d = os.path.abspath(rest[0])
        res = check(d, opt.get('mp4'), opt.get('words'))
        if '--json' in rest:
            print(json.dumps([dict(rule=a, lvl=b, msg=c) for a, b, c in res], ensure_ascii=False, indent=1))
        else:
            red = [x for x in res if x[1] == 'red']
            for a, b, c in res:
                print('%s %s: %s' % ({'red': 'КРАСНЫЙ', 'yellow': 'жёлтый ', 'skip': 'пропуск '}[b], a, c))
            print('%s: красных %d, жёлтых %d, не проверено %d' % (os.path.basename(d), len(red), sum(x[1] == 'yellow' for x in res),
                                                                 sum(x[1] == 'skip' for x in res)))
        return 1 if any(x[1] == 'red' for x in res) else 0
    raise SystemExit('команда: check | rules | book | map | version')


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
