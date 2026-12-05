#!/usr/bin/env python3
"""Инструменты Playwright MCP из Bash — когда в заходе нет mcp__playwright (старый заход, другой агент).

Тот же сервер и конфиг, что у «C» (_private/b-mcp.json), рабочий Chrome «G» по CDP 9222. Памятка — docs/BROWSER-C.md.
Каждый запуск — новое подключение; вкладки живут в Chrome между запусками. Своя вкладка ищется по --tab <кусок URL>
(выбирается browser_tabs select), без --tab — открывается новая (--new). Чужие вкладки не трогать.

  python3 tools/browser_mcp.py --new browser_navigate '{"url":"https://chka.am"}'
  python3 tools/browser_mcp.py --tab tiktok.com browser_snapshot '{}' browser_click '{"target":"e12","element":"Post"}'
  # target — ref из снимка ЭТОГО же запуска или уникальный селектор ('text=Выбрать видео', 'button:has-text("Далее")')
  python3 tools/browser_mcp.py --tabs                      # список вкладок
Вывод: текст ответа каждого инструмента (снимки страниц длинные — --max N символов, по умолчанию 6000).
"""
import json, re, sys
from browser_selftest import MCP, CFG, ensure_chrome

DENY = re.compile(r"cookie|storage|run_code_unsafe")  # входы соцсетей — не читать (как b-deny.txt)


def main(argv):
    mx = 6000
    if "--max" in argv:
        i = argv.index("--max"); mx = int(argv[i + 1]); del argv[i:i + 2]
    tab = None
    if "--tab" in argv:
        i = argv.index("--tab"); tab = argv[i + 1]; del argv[i:i + 2]
    new = "--new" in argv and not argv.remove("--new")
    only_tabs = "--tabs" in argv and not argv.remove("--tabs")
    if not ensure_chrome():
        print("нет Chrome на 9222"); return 2
    m = MCP(json.loads(CFG.read_text())["mcpServers"]["playwright"])
    code = 0
    try:
        m.call("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                              "clientInfo": {"name": "chka-browser-mcp", "version": "1"}})
        m.p.stdin.write(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n"); m.p.stdin.flush()
        tabs = m.tool("browser_tabs", action="list")
        if only_tabs:
            print(tabs); return 0
        if new:
            print(m.tool("browser_tabs", action="new")[:mx])
        elif tab:
            hit = [l for l in tabs.splitlines() if re.match(r"^- \d+:", l) and tab in l]
            if not hit:
                print(f"вкладки с «{tab}» нет:\n{tabs}"); return 1
            idx = int(re.match(r"^- (\d+):", hit[-1]).group(1))
            m.tool("browser_tabs", action="select", index=idx)
        steps = argv
        for name, a in zip(steps[0::2], steps[1::2]):
            if DENY.search(name):
                print(f"{name}: запрещено (cookie/storage/run_code_unsafe)"); return 1
            try:
                if a.startswith("@"):  # аргументы из JSON-файла (длинный текст подписи и т.п.)
                    a = open(a[1:], encoding="utf-8").read()
                out = m.tool(name, **json.loads(a))
                print(f"## {name}\n{out[:mx]}")
            except Exception as e:
                print(f"## {name} ОШИБКА\n{str(e)[:mx]}"); code = 1; break
    finally:
        m.close()
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
