# Браузер для «C» — памятка

«C» (заходы раннера) управляет **рабочим Chrome «G»** через официальный Playwright MCP (Microsoft, `@playwright/mcp`).
Новый браузер не поднимается: MCP подключается к уже запущенному Chrome по CDP `127.0.0.1:9222`
(профиль `~/chka-helper/chrome-agent`, там уже выполнен вход в соцсети музея).

## Где что
- Конфиг MCP — `_private/b-mcp.json` (вне git); раннер передаёт его обоим вызовам `claude` (`--mcp-config`).
- Пакет — `_private/mcp-browser/node_modules/@playwright/mcp` (браузеры Playwright не скачиваются).
- Права — `_private/b-allow.txt`: `mcp__playwright`; в `_private/b-deny.txt` закрыты куки, local/sessionStorage, storage_state и `browser_run_code_unsafe`.
- Файлы MCP без имени (снимки страниц `page-*.yml`, логи консоли) — `report/browser-c/` (вне git).

## Проверка (2 c)
```
python3 tools/browser_selftest.py          # chka.am → report/browser-c/selftest.png + заголовок; ИТОГ: ЗЕЛЁНЫЙ
python3 tools/browser_selftest.py --port   # только порт 9222
```
Chrome закрыт → self-test сам кладёт пустой файл `~/chka-helper/inbox/agent-chrome` и ждёт до 40 с.

## Как пользоваться в заходе
1. Сначала `mcp__playwright__browser_tabs` action=`new` — **своя вкладка**. Вкладки «G» не трогать (CDP видит все вкладки профиля).
2. `browser_navigate` → `browser_snapshot` (дерево страницы с ref) → `browser_click` / `browser_type` / `browser_fill_form` / `browser_select_option`.
   Цель `target` — ref из последнего снимка или селектор: `getByRole('button', { name: 'Далее' })`, `text=…`, CSS.
3. Загрузка файла с диска: `browser_click` по кнопке выбора файла → в ответе «File chooser» → `browser_file_upload` с **абсолютным** путём внутри репозитория.
4. Скрин: `browser_take_screenshot` filename=`report/<папка>/<имя>.png`.
5. В конце — `browser_tabs` action=`close` index=<своя>. Закрытие вкладки форму не отправляет.

Нет инструментов `mcp__playwright` в заходе (старый процесс, другой агент) — то же самое из Bash:
```
python3 tools/browser_mcp.py --tabs
python3 tools/browser_mcp.py --new browser_navigate '{"url":"https://chka.am"}'
python3 tools/browser_mcp.py --tab tiktokstudio browser_click '{"target":"getByRole(…)","element":"…"}' browser_file_upload '{"paths":["/abs/path.mp4"]}'
python3 tools/browser_mcp.py --tab studio.youtube browser_type @args.json     # длинный текст — аргументы из JSON-файла
```
Каждый запуск — новое подключение: ref живут только внутри одного запуска, а выбор файла (`click` → `file_upload`) — в одном запуске.

## Правила
- Пароли не вводить и не читать; не входить в аккаунты (разлогинило — стоп, строка в отчёте); куки и хранилища не читать.
- Настройки аккаунтов и каналов не менять (пример: YouTube просит подтвердить телефон для своего значка — «Отмена»).
- Ничего не покупать, рекламу («Продвигать») не запускать, чужие посты и сообщения не трогать.
- «Опубликовать / Поделиться / Запланировать / Сохранить» на площадках — **только по явной задаче советника**, где прямо сказано, что и когда выходит. Без неё — дойти до последней кнопки, скрин, стоп.
- YouTube Studio сохраняет черновик «с ограниченным доступом» сразу после загрузки файла — даже пробная загрузка оставляет черновик на канале; писать это в отчёт.
- Пробный путь по площадкам с номерами шагов — `report/publish/2026-12-05/` (TikTok Studio, YouTube Studio, Meta Business Suite).

## Как выложить ролик одной командой (с 06.12, `tools/publish_social.mjs`)
Только по явной задаче советника (что, где, когда). Перед выкладкой — `python3 tools/build_video.py --publish-check content/out/g-rN.mp4` («обложка: зелёная»).
```
node tools/publish_social.mjs --video content/out/g-rN.mp4 --cover content/out/g-rN-cover.jpg \
     --caption content/out/g-rN-caption.txt --at "ГГГГ-ММ-ДД ЧЧ:ММ" --platforms tiktok,youtube --dry-run   # потом --go
node tools/publish_social.mjs ... --platforms meta --now --dry-run    # Instagram Reels + Facebook «Չկա Museum»; --go --now — сразу
```
- Время `--at` — Asia/Yerevan, минуты кратны 5, не ближе 20 мин. TikTok и YouTube — только по расписанию; Meta — только `--now` (расписание Meta не записано).
- Перед каждой площадкой ищет ролик по первым 30 знакам подписи в списке контента (TikTok Studio, YouTube Studio Shorts+Видео, Business Suite опубликованные+запланированные). Нашёл → площадку пропускает (код 3). Повторный запуск дублей не делает.
- TikTok: подпись целиком, обложка — файл (`Изменить обложку`), дата/время, подтверждение «проверка ещё идёт» → `Опубликовать` (ролик всё равно уходит в расписание); после — ищет строку с временем в списке. Старая незаконченная загрузка в форме сбрасывается.
- YouTube: название = первое предложение подписи + `#shorts` (`--title` — своё), описание = подпись, «не для детей», расписание; свой значок не ставит (просит телефон) — обложка = первый кадр. Ждёт конец загрузки до «Запланировать». `--dry-run` останавливается ДО файла (Studio сразу пишет черновик).
- Meta: «Где опубликовать» должно быть «Չկա Museum и chka_am», иначе стоп; обложка — «Миниатюра → Загрузить изображение» на шаге «Создание»; «Далее» — нижняя (у ленты миниатюр своя «Далее»).
- Скрин — только в конце площадки: `report/publish/<дата>/<площадка>-final.png` (ошибка — `-error.png`). Ошибка вида «не нашёл кнопку X»; при `--go` вкладка с ошибкой остаётся открытой — довести руками через MCP, затем поправить скрипт.
- Коды: 0 — всё; 1 — площадка упала; 2 — аргументы/Chrome; 3 — дубль пропущен.

## Карусель Google (с 07.12, `tools/google_pool.mjs`)
В рабочем Chrome вошли 7 аккаунтов (#1…#7; `authuser=N-1`). Адреса — только в `_private/google-pool.json`, трата — в `_private/google-pool-ledger.json` (оба вне git). В git, lessons, журнал — только номера и маска «na***». Роли: `never` (#1, основной аккаунт Нарека — не выдаётся и не открывается), `pool`, `try` (бренд; в переключателе его нет).
```
node tools/google_pool.mjs list [--no-probe]        # номер, маска, роль, кредиты Flow сегодня, траты, статус
node tools/google_pool.mjs pick flow|gemini          # номер аккаунта с остатком (flow — максимум кредитов)
node tools/google_pool.mjs spend flow|gemini N 20 "заметка"   # записать трату (… limit — отметить упёртый лимит)
node tools/google_pool.mjs check gemini|notebooklm   # открывается ли сервис у каждого
```
- Скрипт открывает свою вкладку (чужие не трогает), читает кредиты из меню аватара Flow, ничего не вводит и не принимает. Статус `consent-gate` = в Flow окно согласия/первого входа: аккаунт пропускается (принять может только Нарек); `login` — разлогинен.
- Flow: 50 бонусов в день на аккаунт; Veo 3.1 Lite 8 с = 10, Fast 8 с = 20 (Fast/Quality «устареют 7 дек.» — дальше Lite и Omni). Gemini веб: бесплатный план, счётчика лимита нет — упёрся → `spend … limit`.
- Фото тест-драйва — `report/google-pool/README.md`. agy на другой аккаунт — только руками Нарека (повторный вход через браузер).

### Тест-драйв №2 (07.12): «Задача» Gemini и блокнот NotebookLM
Отчёты: `report/google-pool/tasks-nikolay.md`, `report/google-pool/notebook-pogos.md`. Аккаунт #2 (Pro; на бесплатном «Задача» не проверялась).
- **Gemini «Задача»**: есть. Под полем ввода переключатель «Чат | Задача» (агент Hydrogen), включается кликом по «Задача». Запрос про фото собора Николая → ~3–4 мин, Google Search + чтение Commons, таблица из 8 строк с лицензиями. Проверено 3 ссылки Commons: открываются, лицензии PD верны (3/3); loc.gov закрыт бот-защитой — не проверена. Доступ к почте/Drive/платежам не просился.
- **Блокнот** (теперь «Gemini Notebook», `notebook.google.com/?authuser=N`): файл sources.md принят, блокнот сам назвался по содержимому; 8 ссылок через «Сайты» приняты; ответ на вопрос ~1 мин, 5 историй со сносками [n] на фрагменты. Ответ на русском, армянского в тексте нет (не запрашивали).
- Грабли: «Добавить» в окне «Сайты» не включается при `insertText` и при запятой в адресе — только `fill()` и `%2C`; ссылки из старых списков бывают мёртвыми/подменёнными (avproduction.am → казино, источник попал в блокнот); сноски — не дословные кавычки, сверять по клику.
- **Когда использовать:** «Задача» — первый обход источников и лицензий по зданию (Commons/PD-обзор), результат не принимать на веру: открывать ссылки, сверять лицензию и год. NotebookLM — истории и споры для сценариев из уже собранного пакета `sources/`; перед сценарием сверять сноски. Лимиты: счётчика нет; один заход потратил 1 запрос Gemini и 1 блокнот на аккаунте #2, лимит не достигнут.

## Google: поставил и пошёл (с 07.12, `tools/google_jobs.mjs`)
**Правило: Google — только `submit` → своя работа дальше → `collect`. Ждать у окна запрещено** (опросы и снимки жгут лимит; «C» не простаивает).
```
node tools/google_jobs.mjs submit gemini '#3' запрос.txt          # чат Gemini (--want image — картинка), сразу выходит
node tools/google_jobs.mjs submit gemini auto запрос.txt          # аккаунт сам: не #1, без лимита сегодня, меньше всего ждущих
node tools/google_jobs.mjs submit task '#2' запрос.txt            # Gemini «Задача» (по умолчанию 30 мин)
node tools/google_jobs.mjs submit flow '#2' промпт.txt            # Flow: новый проект + промпт (6 мин), результат mp4
node tools/google_jobs.mjs submit notebook '#2' вопрос.txt --notebook <id|ссылка>   # или первой строкой файла «notebook: <id>»
node tools/google_jobs.mjs collect                                # БЕЗ ИИ: у кого подошло время — забрать; не готово — перенести
node tools/google_jobs.mjs status                                 # ждут / готово / лимит / упало
```
- Те же команды работают и как `google_pool.mjs submit|collect|status`. Флаги: `--expect мин` (готово примерно через; по умолчанию текст 2, картинка 3, Flow 6, «Задача» 30), `--out путь` (куда положить; по умолчанию `report/google-pool/async/<id>-<сервис>.txt|png|mp4`), `--want text|image|video`.
- Учёт заданий — `_private/google-jobs.json` (вне git: там ссылки на чаты/проекты). Статусы: `waiting` → `done` | `limit` (отмечается в учёте карусели, `auto` этот аккаунт пропускает) | `failed` (ушёл не тот ответ/не дождались за 4×expect).
- `collect` открывает свою вкладку на каждое подошедшее задание, читает страницу текстом/DOM (Gemini: последний `model-response`, нет кнопки «Остановить»; блокнот: у последнего `chat-message` есть «Копировать ответ»; Flow: `<video>` без прогресса), скриншотов нет. Запускать между своими делами или помощником (`google-collect`).
- Flow собирается по DOM без проверки на живом ролике: первый реальный запуск — смотреть `status`, при сбое чинить скрипт (не руками).
