# Ролик «Крепость и „Горе от ума“» (krepost-v1, 58 с)

Девять сцен, каждая — свой файл `S1…S9.tsx` и свой mp4; склейка без пересжатия. Такты и субтитры — `time.mjs` (голос не переписан, срезана только тишина), звук — `sound.mjs` → `sound.json` → `tools/sound_system.py recipe`.

- Черновик: `node content/remotion/krepost/render.mjs --draft` (половина размера, 30 к/с). Чистовик — без ключа. Одна сцена: `--scenes s7`.
- Кадры листом: `--stills 7.7,18.4 --tag r1`. Обложка: `--cover`.
- Звук: `node content/remotion/krepost/sound.mjs report/studio/krepost/full/video.mp4 content/out/krepost-v1.mp4 && python3 tools/sound_system.py recipe content/remotion/krepost/sound.json`.
- Порог LRA снят параметром `lra_min: 0` в рецепте (сам `sound_system.py` не тронут).
- `assets/`: гравюра зала (Гагарин, 1847), снимок дворца (Ермаков, 1882; `palace-mat.jpg` — он же в паспарту), план «Эривань» 1830 года. Источники — `content/out/krepost-credits.txt`.
- Стены и дома крепости — условный макет по линиям плана, не реконструкция. Табличка на стене — условная, текст настоящей плиты другой.
