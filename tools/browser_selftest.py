#!/usr/bin/env python3
"""Self-test браузера «C»: Playwright MCP по CDP к рабочему Chrome «G» (порт 9222).

Говорит с тем же MCP-сервером, что получает заход «C» (_private/b-mcp.json), напрямую по stdio (JSON-RPC),
без claude и без ключей — поэтому работает и изнутри захода раннера. Памятка — docs/BROWSER-C.md.
  1. Порт 9222 закрыт → пустой файл ~/chka-helper/inbox/agent-chrome (Техник поднимает Chrome), ждёт до 40 с.
  2. MCP: список инструментов → СВОЯ новая вкладка → https://chka.am → скрин report/browser-c/selftest.png
     → заголовок → закрыть свою вкладку (чужие вкладки «G» не трогаются).
  3. Зелёный: свежий скрин > 10 КБ, заголовок непустой, есть browser_file_upload/click/type/take_screenshot.

  python3 tools/browser_selftest.py [--url URL] [--png путь]
  python3 tools/browser_selftest.py --port      # только порт CDP
Код: 0 зелёный, 1 красный, 2 нет Chrome / нет конфига.
"""
import json, pathlib, re, subprocess, sys, threading, time, urllib.request, queue as q

ROOT = pathlib.Path(__file__).resolve().parent.parent
CFG = ROOT / "_private" / "b-mcp.json"
CDP = "http://127.0.0.1:9222/json/version"
INBOX = pathlib.Path.home() / "chka-helper" / "inbox" / "agent-chrome"
NEED = {"browser_tabs", "browser_navigate", "browser_click", "browser_type", "browser_fill_form",
        "browser_file_upload", "browser_take_screenshot", "browser_snapshot"}


def arg(name, default):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


def port_open():
    try:
        return json.loads(urllib.request.urlopen(CDP, timeout=3).read()).get("Browser", "?")
    except Exception:
        return None


def ensure_chrome():
    b = port_open()
    if b:
        return b
    try:
        INBOX.parent.mkdir(parents=True, exist_ok=True)
        INBOX.touch()
        print("порт 9222 закрыт → ~/chka-helper/inbox/agent-chrome, жду Chrome…")
    except OSError as e:
        print(f"нет доступа к ~/chka-helper/inbox: {e}")
    for _ in range(20):
        time.sleep(2)
        b = port_open()
        if b:
            return b
    return None


class MCP:
    def __init__(self, spec):
        self.p = subprocess.Popen([spec["command"], *spec.get("args", [])], cwd=ROOT, stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, bufsize=1)
        self.inbox, self.n = q.Queue(), 0
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        for line in self.p.stdout:
            try:
                self.inbox.put(json.loads(line))
            except ValueError:
                pass

    def call(self, method, params=None, timeout=120):
        self.n += 1
        self.p.stdin.write(json.dumps({"jsonrpc": "2.0", "id": self.n, "method": method, "params": params or {}}) + "\n")
        self.p.stdin.flush()
        end = time.time() + timeout
        while time.time() < end:
            try:
                m = self.inbox.get(timeout=1)
            except q.Empty:
                continue
            if m.get("id") == self.n and ("result" in m or "error" in m):
                if "error" in m:
                    raise RuntimeError(f"{method}: {m['error']}")
                return m["result"]
        raise TimeoutError(method)

    def tool(self, name, **a):
        r = self.call("tools/call", {"name": name, "arguments": a})
        text = "\n".join(c.get("text", "") for c in r.get("content", []) if c.get("type") == "text")
        if r.get("isError"):
            raise RuntimeError(f"{name}: {text[:400]}")
        return text

    def close(self):
        try:
            self.p.stdin.close()
            self.p.wait(timeout=10)
        except Exception:
            self.p.kill()


def main():
    b = ensure_chrome()
    if not b:
        print("ИТОГ: КРАСНЫЙ — рабочий Chrome (порт 9222) не поднялся"); return 2
    print(f"CDP 9222: {b}")
    if "--port" in sys.argv:
        print("ИТОГ: ЗЕЛЁНЫЙ (только порт)"); return 0
    if not CFG.exists():
        print(f"ИТОГ: КРАСНЫЙ — нет {CFG}"); return 2
    url = arg("--url", "https://chka.am")
    png = (ROOT / arg("--png", "report/browser-c/selftest.png")).resolve()
    png.parent.mkdir(parents=True, exist_ok=True)
    t0, ok, title, mine = time.time(), False, "", None
    m = MCP(json.loads(CFG.read_text())["mcpServers"]["playwright"])
    try:
        m.call("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                              "clientInfo": {"name": "chka-selftest", "version": "1"}})
        m.p.stdin.write(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n"); m.p.stdin.flush()
        tools = {t["name"] for t in m.call("tools/list")["tools"]}
        miss = NEED - tools
        print(f"инструментов MCP: {len(tools)}; нужных нет: {sorted(miss) or 'все есть'}")
        before = m.tool("browser_tabs", action="list")
        n_before = len(re.findall(r"^- \d+:", before, re.M))
        t = m.tool("browser_tabs", action="new")
        idx = re.findall(r"^- (\d+):.*\(current\)", t, re.M)
        mine = int(idx[0]) if idx else None
        print(f"вкладок до: {n_before}; своя новая: {mine}")
        nav = m.tool("browser_navigate", url=url)
        mt = re.search(r"Page Title:\s*(.+)", nav)
        title = mt.group(1).strip() if mt else ""
        m.tool("browser_wait_for", time=3)
        m.tool("browser_take_screenshot", filename=str(png), type="png")
        fresh = png.exists() and png.stat().st_mtime >= t0 and png.stat().st_size > 10_000
        print(f"заголовок: {title or 'НЕТ'}")
        print(f"скрин: {png.relative_to(ROOT)} {str(png.stat().st_size) + ' Б' if fresh else 'НЕТ / старый'}")
        ok = fresh and bool(title) and not miss
    except Exception as e:
        print(f"ОШИБКА: {e}")
        err = m.p.stderr.read1(4000) if hasattr(m.p.stderr, "read1") else ""
        if err:
            print(err[-800:])
    finally:
        try:
            if mine is not None:
                m.tool("browser_tabs", action="close", index=mine)
                print(f"своя вкладка {mine} закрыта")
        except Exception as e:
            print(f"вкладку закрыть не вышло: {e}")
        m.close()
    print(f"({time.time() - t0:.0f} с)")
    print("ИТОГ: ЗЕЛЁНЫЙ" if ok else "ИТОГ: КРАСНЫЙ")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
