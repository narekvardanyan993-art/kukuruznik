#!/usr/bin/env python3
"""Фото для образцов роликов. Источник — Openverse (api.openverse.org, без ключа):
берём ТОЛЬКО CC0 и Public Domain Mark — коммерческое использование без условий.
Автор, ссылка и лицензия каждого скачанного фото пишутся в ../assets/credits.json
(из него собирается credits.md). Unsplash napi отвечает 403 (защита от ботов).

  python3 -I photos.py search "<запрос>" [N]   — id | лицензия | размер | источник | автор | название
  python3 -I photos.py get <id> <файл.jpg>      — скачать оригинал + строка в credits.json
"""
import json, os, sys, urllib.error, urllib.parse, urllib.request

UA = {"User-Agent": "samples-builder/1.0 (python urllib)"}
HERE = os.path.dirname(os.path.abspath(__file__))
CREDITS = os.path.join(HERE, "..", "assets", "credits.json")
API = "https://api.openverse.org/v1/images/"
OK_LIC = {"cc0", "pdm"}


BROWSER = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 "
                          "(KHTML, like Gecko) Version/17.0 Safari/605.1.15",
           "Accept": "image/avif,image/webp,image/*,*/*;q=0.8"}


def fetch(url, referer=None):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        if e.code != 403:
            raise
    h = dict(BROWSER)
    if referer:
        h["Referer"] = referer
    with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=60) as r:
        return r.read()


def search(q, n=20):
    url = API + "?" + urllib.parse.urlencode(
        {"q": q, "license": "cc0,pdm", "page_size": n, "size": "large", "mature": "false"})
    d = json.loads(fetch(url))
    for p in d.get("results", []):
        print(p["id"], "|", p["license"], "|", p.get("width"), "x", p.get("height"), "|",
              p.get("source"), "|", (p.get("creator") or "")[:24], "|", (p.get("title") or "")[:60])


def get(pid, out):
    p = json.loads(fetch(API + pid + "/"))
    if p["license"] not in OK_LIC:
        sys.exit("лицензия %s — не берём (только cc0/pdm): %s" % (p["license"], pid))
    data = fetch(p["url"], p.get("foreign_landing_url"))
    with open(out, "wb") as f:
        f.write(data)
    cred = json.load(open(CREDITS)) if os.path.exists(CREDITS) else {}
    cred[os.path.basename(out)] = {
        "id": pid, "title": p.get("title") or "", "author": p.get("creator") or "unknown",
        "author_url": p.get("creator_url") or "", "page": p.get("foreign_landing_url") or "",
        "source": p.get("source"), "license": p["license"].upper(),
        "license_url": p.get("license_url") or "", "size": [p.get("width"), p.get("height")]}
    json.dump(cred, open(CREDITS, "w"), ensure_ascii=False, indent=1)
    print("ok", out, len(data) // 1024, "KB", p.get("width"), "x", p.get("height"), p.get("source"))


if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] == "search":
        search(a[1], int(a[2]) if len(a) > 2 else 20)
    elif a and a[0] == "multi":          # multi N "запрос 1" "запрос 2" …
        for q in a[2:]:
            print("==", q)
            try:
                search(q, int(a[1]))
            except Exception as e:
                print("ERR", e)
    elif a and a[0] == "get":
        get(a[1], a[2])
    elif a and a[0] == "getmany":        # getmany <папка> id=имя id=имя …
        for pair in a[2:]:
            pid, nm = pair.split("=")
            try:
                get(pid, os.path.join(a[1], nm + ".jpg"))
            except Exception as e:
                print("ERR", nm, e)
    else:
        print(__doc__)
