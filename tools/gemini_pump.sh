#!/bin/zsh
# «Насос веб-Gemini» без ИИ (Нарек 16.12 02:10): launchd am.chka.geminipump запускает каждые 10 мин.
# Логика — tools/gemini_pump.mjs (collect готового + отправка ОДНОГО следующего запроса из _private/gemini-in/).
# Выключатель: touch _private/gemini-pump.off (убрать файл — включить). Подробности — docs/GEMINI-PUMP.md.
cd /Users/narekvardanyan/chka.am || exit 1
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
mkdir -p _private/runs _private/gemini-in _private/gemini-out
[ -f _private/gemini-pump.off ] && exit 0
exec node tools/gemini_pump.mjs "$@" >> _private/runs/gemini-pump.out 2>&1
