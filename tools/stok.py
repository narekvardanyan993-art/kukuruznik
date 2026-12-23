#!/usr/bin/env python3
"""Скачать бесплатную съёмку или снимок (разрешение Нарека 24.12.2026): только Pexels и Wikimedia, только в work/<тема>/.
python3 tools/stok.py <прямая https-ссылка на файл> work/<тема>/<папка>/<имя>.mp4|jpg|png|webm|webp
Файл до 300 МБ; рядом дописывается ISTOCHNIKI.md: файл, ссылка, дата (автора и лицензию дописать руками со страницы)."""
import datetime
import sys
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOSTS = ('videos.pexels.com', 'images.pexels.com', 'upload.wikimedia.org')
EXT = ('.mp4', '.webm', '.jpg', '.jpeg', '.png', '.webp')
MAX = 300 * 1024 * 1024


def ok(url):
    u = urllib.parse.urlsplit(url)
    return u.scheme == 'https' and u.hostname in HOSTS and u.port in (None, 443) and not u.username


class Same(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not ok(newurl):
            raise SystemExit('СТОП: перенаправление на чужой сайт')
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def main():
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    url, out = sys.argv[1], (ROOT / sys.argv[2]).resolve()
    if not ok(url):
        raise SystemExit('СТОП: можно только %s' % ', '.join(HOSTS))
    if (ROOT / 'work').resolve() not in out.parents or out.suffix.lower() not in EXT:
        raise SystemExit('СТОП: сохранять только в work/… с расширением %s' % ' '.join(EXT))
    if out.exists():
        raise SystemExit('уже есть: %s' % out.relative_to(ROOT))
    out.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={'User-Agent': 'chka.am-museum/1.0 (https://chka.am)'})
    part, n = out.with_name(out.name + '.part'), 0
    with urllib.request.build_opener(Same).open(req, timeout=60) as r, open(part, 'wb') as f:
        if not (r.headers.get('Content-Type') or '').startswith(('video/', 'image/', 'application/octet-stream', 'binary/')):
            raise SystemExit('СТОП: это не видео и не картинка')
        while True:
            b = r.read(1 << 20)
            if not b:
                break
            n += len(b)
            if n > MAX:
                raise SystemExit('СТОП: файл больше 300 МБ')
            f.write(b)
    part.rename(out)
    with open(out.parent / 'ISTOCHNIKI.md', 'a', encoding='utf-8') as f:
        f.write('- %s · %s · %s · автор и лицензия: \n' % (out.name, url, datetime.date.today()))
    print('скачано %s, %.1f МБ' % (out.relative_to(ROOT), n / 1e6))


if __name__ == '__main__':
    main()
