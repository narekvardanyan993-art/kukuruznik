#!/bin/bash
# MCP-сервер claude-video-vision 1.4.0 для раннера «C» (подключён в _private/b-mcp.json как "video-vision").
# Код — закреплённая версия в _private/mcp-video-vision (npm install --ignore-scripts, без npx @latest:
# так обновление пакета в npm не подменит код без нашего ведома). Аудит — report/video-vision/audit.md.
# ffmpeg/ffprobe — из _bin/. Ключ Gemini — только из _private/gemini-api.key, в окружение процесса сервера;
# старый GEMINI_API_KEY из окружения Мака сбрасывается. Ключ не печатать.
REPO="$(cd "$(dirname "$0")/.." && pwd)"
export PATH="$REPO/_bin:/usr/local/bin:/opt/homebrew/bin:$PATH"
unset GEMINI_API_KEY OPENAI_API_KEY
if [ -s "$REPO/_private/gemini-api.key" ]; then
  GEMINI_API_KEY="$(grep -oE 'AIza[0-9A-Za-z_-]{35}' "$REPO/_private/gemini-api.key" | head -1)"
  [ -n "$GEMINI_API_KEY" ] || GEMINI_API_KEY="$(tr -d '\n\r' < "$REPO/_private/gemini-api.key")"
  export GEMINI_API_KEY
fi
exec /usr/local/bin/node "$REPO/_private/mcp-video-vision/node_modules/claude-video-vision/dist/index.js"
