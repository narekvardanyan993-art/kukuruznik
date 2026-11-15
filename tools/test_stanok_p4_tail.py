#!/usr/bin/env python3
"""Тесты хвоста П4 станка (без браузера): actor, show, config, channel, insert --wx, vcmp и гейт G14 — зелёный путь и красные случаи.

  python3 tools/test_stanok_p4_tail.py            # все тесты; код выхода 0 — зелёные
Материал — настоящие ролики Погоса: петля собаки vid_b_dog_day.mp4 и куски Veo-собаки из живого шоу B (уход 0–8,5 с, возврат Flow
34–43,2 с), вырезанные командой станка clip. Всё идёт во временных копиях здания: кадры и настройки в репозитории не трогаются
(в конце сверяется sha256 настроек и роликов Погоса)."""
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import stanok                          # noqa: E402
import stanok_actor as sa              # noqa: E402
import stanok_insert as si             # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
B = 'tests/pogos-petros'
FRAME = 'pogos_b'
FR = ROOT / B / 'frames'
WIN = '288,880,480,270'                # окно собаки кадра B (прижато к правому краю кадра, как в bshow25)
EDIT = ROOT / 'tools' / 'stanok_fixtures' / 'insert_pogos_b_narek.png'
BOX = [0.05208, 0.72161, 0.46875, 0.95604]
TMP = Path(tempfile.mkdtemp(prefix='p4tail-'))
CLIPS = {}


def clips():
    """Куски Veo-собаки из живого шоу B — один раз на прогон (командой станка clip)."""
    if not CLIPS:
        src = str(FR / 'vid_b_show.mp4')
        CLIPS['out'] = sa.cut_clip(src, str(TMP / 'dog_out.mp4'), [288, 689, 480, 270], (0, 8.5))['file']
        CLIPS['back'] = sa.cut_clip(src, str(TMP / 'dog_back.mp4'), [288, 689, 480, 270], (34, 43.167))['file']
        CLIPS['loop'] = str(FR / 'vid_b_dog_day.mp4')
    return CLIPS


def tb():
    return str(stanok.temp_building(B, FRAME))


def work():
    return Path(tempfile.mkdtemp(prefix='p4tail-work-', dir=TMP))


def red(fn, *words):
    """Вызов обязан упасть ошибкой станка, и в тексте — все слова."""
    try:
        fn()
    except SystemExit as e:
        msg = str(e)
        assert all(w in msg for w in words), 'покраснел, но не тем: %s' % msg[-400:]
        return msg
    raise AssertionError('красный случай не покраснел (ждали: %s)' % ', '.join(words))


def media(bdir, aid, slot):
    cfg = sa.load_cfg(bdir)[0]
    a = next(q for q in sa.frame_cfg(cfg, FRAME)['effects']['actors']['list'] if q['id'] == aid)
    return a['media'].get(slot)


# ---------------------------------------------------------------- actor
def test_actor_loop():
    """Петля героя (собака спит и дышит): файлы mp4, webm, маска в frames/, вариант в настройках, стыки ≤ 3 px, G14 зелёный."""
    b, w = tb(), work()
    rep = sa.actor(b, FRAME, clips()['loop'], '0.4,0.68,0.7,0.84', 'b-dog', vname='vid_b_dog_t', hours=[11, 19], work=w, quiet=True)
    assert rep['mode'] == 'loop', rep['mode']
    assert all(m['jump_px'] <= sa.SEAM_MAX_PX for m in rep['gates']), rep['gates']
    for fn in ('vid_b_dog_t.mp4', 'vid_b_dog_t.webm', 'vid_b_dog_t_mask.png'):
        assert (Path(b) / 'frames' / fn).is_file() and not (Path(b) / 'frames' / fn).is_symlink(), fn
    day = media(b, 'b-dog', 'day')
    assert any(v.get('video') == 'vid_b_dog_t.mp4' and v.get('hours') == [11, 19] for v in day), day
    assert not sa.gate_timing(b, [FRAME])[0]


def test_actor_exit_back():
    """Уход + возврат Flow (вперёд): режим exit, порядок кадров возврата растёт, стыки ≤ 3 px."""
    rep = sa.actor(tb(), FRAME, clips()['out'], WIN, 'b-dog', slot='tap', back_path=clips()['back'], work=work(), dry=True, quiet=True)
    assert rep['mode'] == 'exit', rep['mode']
    assert rep['mirror_diff'] >= sa.MIRROR_MAX, rep['mirror_diff']
    assert all(m['jump_px'] <= sa.SEAM_MAX_PX for m in rep['gates']), rep['gates']


def test_actor_backwards_red():
    """Красный: «возврат» = уход задом наперёд (как до 13.11) — герой идёт задом."""
    red(lambda: sa.actor(tb(), FRAME, clips()['out'], WIN, 'b-dog', slot='tap', back_path=clips()['back'], work=work(), dry=True, quiet=True,
                         _reverse_back=True), 'задом')


def test_actor_seam_red():
    """Красный: ролик лёг на рисунок со сдвигом 6 px — скачок героя на стыке > 3 px."""
    msg = red(lambda: sa.actor(tb(), FRAME, clips()['loop'], '0.4,0.68,0.7,0.84', 'b-dog', work=work(), dry=True, quiet=True, _post_shift=(6, 0)), 'гейты красные')
    assert 'скачок' in msg or 'со сдвигом' in msg, msg


def test_actor_no_back_red():
    """Красный: герой ушёл, ролика возврата нет — станок не возвращает героя задом наперёд."""
    red(lambda: sa.actor(tb(), FRAME, clips()['out'], WIN, 'b-dog', slot='tap', work=work(), dry=True, quiet=True), 'не вернулся')


def test_window_out_red():
    """Красный: окно вылезло за кадр (у actor и у show)."""
    red(lambda: sa.actor(tb(), FRAME, clips()['loop'], '600,880,480,270', 'b-dog', work=work(), dry=True, quiet=True), 'вылезло за кадр')
    red(lambda: sa.show(tb(), FRAME, str(FR / 'vid_b_show.mp4'), hero_out=clips()['out'], hero_back=clips()['back'], window='600,880,480,270',
                        pre=8.5, back_at=34, work=work(), dry=True, quiet=True), 'вылезло за кадр')


# ---------------------------------------------------------------- show
def test_show_timings():
    """Шоу из готового ролика: show.dur / video.t посчитаны сами и равны живым настройкам Погоса."""
    live = sa.frame_cfg(sa.load_cfg(B)[0], FRAME)['effects']['show']
    rep = sa.show(tb(), FRAME, str(FR / 'vid_b_show.mp4'), work=work(), dry=True, quiet=True)
    assert abs(rep['timings']['dur'] - live['dur']) < 1e-3 and rep['timings']['t'] == live['video']['t'], (rep['timings'], live['dur'], live['video']['t'])


def test_show_hero():
    """Шоу + герой: уход до сноса, возврат Flow вперёд после отмотки — гейты зелёные, ролик длиннее на время ухода и стоянки."""
    rep = sa.show(tb(), FRAME, str(FR / 'vid_b_show.mp4'), hero_out=clips()['out'], hero_back=clips()['back'], window=WIN, pre=8.5, back_at=34,
                  work=work(), dry=True, quiet=True)
    assert rep['timings']['t'][1] - rep['timings']['t'][0] > 43.167 + 8, rep['timings']


def test_show_hero_red():
    """Красные: возврат = уход задом наперёд; ролик возврата пущен задом наперёд."""
    for brk in ('hero-mirror', 'hero-reverse'):
        os.environ['STANOK_BREAK'] = brk
        try:
            red(lambda: sa.show(tb(), FRAME, str(FR / 'vid_b_show.mp4'), hero_out=clips()['out'], hero_back=clips()['back'], window=WIN, pre=8.5,
                                back_at=34, work=work(), dry=True, quiet=True), 'задом')
        finally:
            os.environ.pop('STANOK_BREAK', None)


# ---------------------------------------------------------------- G14, config
def test_g14_red():
    """Красный G14: окно ролика в json длиннее ролика; config такую правку не записывает."""
    b = tb()
    cfg = sa.load_cfg(b)[0]
    sa.frame_cfg(cfg, FRAME)['effects']['show']['video']['t'] = [1.0, 50.0]
    sa.frame_cfg(cfg, FRAME)['effects']['show']['dur'] = 52.0
    assert any('не сходятся с длиной ролика' in p for p in sa.gate_timing(b, [FRAME], cfg)[0])
    before = (Path(b) / sa.CFG).read_bytes()
    red(lambda: sa.config(b, 'set', FRAME + '.effects.show.video.t', '[1.0, 50.0]', quiet=True))        # схема: окно ролика длиннее показа
    red(lambda: sa.config(b, 'set', FRAME + '.effects.show.dur', '52', quiet=True), 'тайминги')       # G14: время суток кончается раньше показа
    assert (Path(b) / sa.CFG).read_bytes() == before, 'красная правка config всё же записалась'


def test_config():
    """config: get / set / unset по пути, тип проверяет схема, неизвестный ключ и неверный тип — красные, файл не меняется."""
    b = tb()
    sa.config(b, 'set', FRAME + '.effects.actors.list.b-dog.emotion', 'false', quiet=True)
    a = next(q for q in sa.frame_cfg(sa.load_cfg(b)[0], FRAME)['effects']['actors']['list'] if q['id'] == 'b-dog')
    assert a['emotion'] is False
    before = (Path(b) / sa.CFG).read_bytes()
    red(lambda: sa.config(b, 'set', FRAME + '.effects.show.dur', '"abc"', quiet=True))
    red(lambda: sa.config(b, 'set', FRAME + '.effects.nosuchkey', '1', quiet=True))
    red(lambda: sa.config(b, 'get', FRAME + '.effects.actors.list.no-such-hero', quiet=True), 'нет элемента')
    assert (Path(b) / sa.CFG).read_bytes() == before
    sa.config(b, 'check', quiet=True)


# ---------------------------------------------------------------- channel
def test_channel():
    """channel: пакет контента кадра B (рисунки, ролики героев, шоу, index.json) — проверка зелёная; подменённый файл — красный."""
    out = TMP / 'raw-pogos'
    sa.channel(B, str(out), [FRAME], quiet=True)
    idx = json.loads((out / 'index.json').read_text(encoding='utf-8'))
    kinds = {it['kind'] for it in idx['items']}
    assert {'frame', 'show', 'actor', 'actor-mask'} <= kinds, kinds
    assert not sa.channel_check(str(out))
    vid = next(it['file'] for it in idx['items'] if it['kind'] == 'show')
    shutil.copyfile(FR / 'vid_b_dog_day.mp4', out / vid)
    assert any('не тот' in p for p in sa.channel_check(str(out))), 'подменённый ролик не покраснел'


# ---------------------------------------------------------------- insert --wx
def test_insert_wx():
    """insert --wx snow: картинка варианта + маска снега; дневной рисунок, закат и ночь байт в байт; remove — всё как было."""
    b, w = tb(), work()
    keep = {fn: (FR / fn).read_bytes() for fn in (FRAME + '.webp', FRAME + '_sunset.webp', FRAME + '_night.webp')}
    snow0 = (FR / (FRAME + '_snow.webp')).read_bytes()
    e = si.insert(b, FRAME, EDIT, BOX, iid='wx-test', work=w, quiet=True, wx='snow', actor='b-dog')     # предмет у собаки: картинка под её роликом снега
    fd = Path(b) / 'frames'
    for fn, data in keep.items():
        assert (fd / fn).read_bytes() == data, fn
    assert (fd / (FRAME + '_snow.webp')).read_bytes() != snow0, 'маска снега не пересчитана'
    assert (fd / e['image']).is_file()
    assert si.wx_linked(sa.load_cfg(b)[0], e)
    assert not si.gate_g3_files(b, w)[0]
    si.remove(b, 'wx-test', work=w)
    assert (fd / (FRAME + '_snow.webp')).read_bytes() == snow0
    assert not si.wx_linked(sa.load_cfg(b)[0], e)


# ---------------------------------------------------------------- vcmp
def test_vcmp():
    """Сверка роликов: ролик сам с собой — «тот же»; сдвинутый на полсекунды — красный."""
    v = str(FR / 'vid_b_show.mp4')
    assert not sa.same_video(sa.compare_videos(v, v, step=8))
    sh = sa.cut_clip(v, str(TMP / 'shifted.mp4'), None, (0.5, 43.167))['file']
    assert sa.same_video(sa.compare_videos(v, sh, step=8))


def main():
    guard = {p.name: si.sha(p.read_bytes()) for p in [ROOT / B / sa.CFG] + sorted(FR.glob('vid_b_*'))}
    names = [k for k in sorted(globals()) if k.startswith('test_') and callable(globals()[k])]
    only = sys.argv[1:]
    bad = 0
    for k in names:
        if only and k not in only:
            continue
        try:
            globals()[k]()
            print('ок      %s' % k)
        except Exception as e:          # noqa: BLE001 — тест обязан показать любую поломку
            bad += 1
            print('ПРОВАЛ  %s: %s: %s' % (k, type(e).__name__, str(e)[-600:]))
        except SystemExit as e:
            bad += 1
            print('ПРОВАЛ  %s: SystemExit: %s' % (k, str(e)[-600:]))
    after = {p.name: si.sha(p.read_bytes()) for p in [ROOT / B / sa.CFG] + sorted(FR.glob('vid_b_*'))}
    if after != guard:
        bad += 1
        print('ПРОВАЛ  файлы Погоса в репозитории изменились: %s' % ', '.join(k for k in guard if guard[k] != after.get(k)))
    print('ИТОГ: %s' % ('все тесты зелёные' if not bad else 'красных: %d' % bad))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
