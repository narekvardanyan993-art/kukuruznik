// kit (A6, M2): субтитры в такт голосу. Слова — content/vo/<имя>-words.json ({w, start, end}); каждое появляется, когда его произносят.
// M2 (11.12): вёрстка меряется настоящим шрифтом (fitText): фраза — не больше 2 строк в ширину 700 px, кегль до 75 %;
// не влезло — data-fit-fail (покадровый аудит → красная сборка: фразу делить короче). Три стиля «интересно, но читаемо»:
//   'light' — слово проявляется светом: из мягкого размытия и свечения в чёткое (ВЫБРАН: тише всех, «музей света», не спорит с фото);
//   'pen'   — ключевое слово крупнее, под ним мягко рисуется перо охрой (вариация: для ролика с одним главным словом);
//   'type'  — строка печатается по буквам с мигающим курсором (вариация: документы, письма, цитаты чиновников).
// Ключевое слово (keywords — основы слов) во всех стилях — охрой. Подложка — мягкая тень-виньетка, без «таблетки».
// Безопасная зона TikTok: x 110–840 (справа кнопки), y по умолчанию 1180.
import React from 'react';
import { useCurrentFrame, useVideoConfig } from 'remotion';
import { SERIF, ACCENT, LOOK, clamp01, easeOut, prog } from './core';
import { fitText } from './fit';

export type Word = { w: string; start: number; end: number };
export type SubStyle = 'light' | 'pen' | 'type';
type Props = { words: Word[]; offset?: number; keywords?: string[]; y?: number; size?: number; color?: string; accent?: string; maxChars?: number;
  from?: number; to?: number; style?: SubStyle; backing?: string; shadow?: string; plate?: boolean };

const norm = (s: string) => s.toLowerCase().replace(/[։,՝՞՜.!?«»"“”…()\-–—]/g, '');
export const SUB_X = 110, SUB_W = 730, SUB_MAXW = 700;

// разбить слова на фразы: конец предложения / пауза > 0,35 с / длина строки
export const phrasesOf = (words: Word[], maxChars = 24): Word[][] => {
  const out: Word[][] = [];
  let cur: Word[] = [];
  let len = 0;
  words.forEach((w, i) => {
    const prev = words[i - 1];
    const gap = prev ? w.start - prev.end : 0;
    if (cur.length && (len + w.w.length + 1 > maxChars * 2 || gap > 0.35 || /[։.!?]$/.test(prev?.w || ''))) { out.push(cur); cur = []; len = 0; }
    cur.push(w);
    len += w.w.length + 1;
  });
  if (cur.length) out.push(cur);
  return out;
};

// строки фразы по замеру шрифта: слова в порядке, по строкам fitText (у слов нет пробелов внутри — разбиение однозначно)
const layout = (ph: Word[], size: number, keyScale: number, isKey: (w: Word) => boolean) => {
  // ключевое слово в стиле 'pen' крупнее: меряем с запасом — добавляем к слову ширину, как если бы оно было крупнее
  const text = ph.map((w) => w.w).join(' ');
  const r = fitText(text, { family: SERIF, weight: 600, size, minSize: Math.round(size * 0.75), maxW: keyScale > 1 ? SUB_MAXW / (1 + (keyScale - 1) * 0.5) : SUB_MAXW, maxLines: 2 });
  const lines: Word[][] = [];
  let k = 0;
  for (const l of r.lines) { const n = l.split(' ').length; lines.push(ph.slice(k, k + n)); k += n; }
  return { ...r, lines, isKey };
};

export const Subtitles: React.FC<Props> = ({ words, offset = 0, keywords = [], y = 1180, size = 54, color = LOOK.white, accent = ACCENT, maxChars = 20, from = -1e9, to = 1e9, style = 'light', backing, shadow, plate }) => {
  // v4 Конд (15.12): тёмный план (смена полярности, эталоны Нарека) — светлые субтитры: свой цвет, подложка и тень на отрезке subs
  // v3 (g-market, Нарек 17.12): plate — субтитры на плашке в цвете палитры (тушь вида C, светлый текст ≈ 13:1, ключ охрой ≈ 8:1), без тени
  const TS = plate ? 'none' : (shadow ?? LOOK.textShadow);
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = f / fps;
  const ph = phrasesOf(words.filter((w) => w.start + offset >= from - 0.01 && w.start + offset < to), maxChars);
  // v5 Конд (16.12): хвост фразы (+0,25 с) обрезается входом СЛЕДУЮЩЕЙ фразы голоса, даже если она в другом отрезке subs
  // (v4: на стыке отрезков 16,8 с и 23,1 с старая фраза ещё таяла, а новая уже входила на той же строке — наложение 74 px)
  const endOf = (p: Word[]) => {
    const last = p[p.length - 1];
    const nx = words.find((w) => w.start > last.end - 1e-6 && !p.includes(w));
    return Math.min(last.end + offset + 0.25, nx ? nx.start + offset - 0.1 : 1e9);
  };
  const cur = ph.find((p) => t >= p[0].start + offset - 0.08 && t <= endOf(p));
  if (!cur) return null;
  const tEnd = endOf(cur);
  const out = 1 - prog(t, tEnd - 0.14, 0.14);
  const keys = keywords.map(norm);
  const isKey = (w: Word) => keys.some((k) => k && norm(w.w).includes(k));
  const KEY = style === 'pen' ? 1.22 : 1;
  const L = layout(cur, size, cur.some(isKey) ? KEY : 1, isKey);
  const lh = L.size * 1.24;
  // курсор стиля 'type': буквы фразы печатаются со скоростью голоса (слово — за своё время)
  const typed = (w: Word) => clamp01((t - (w.start + offset)) / Math.max(0.12, (w.end - w.start) * 0.9));
  const lastTyped = cur.filter((w) => t >= w.start + offset).pop();
  return (
    <div data-plate="0" data-fit-fail={L.ok ? undefined : cur.map((w) => w.w).join(' ').slice(0, 40)}
      style={{ position: 'absolute', left: SUB_X, width: SUB_W, top: y - 8, height: L.lines.length * lh * (KEY > 1 ? 1.12 : 1) + 24, opacity: out }}>
      {/* подложка: мягкая виньетка, без формы — читается на светлом небе и на тёмной стене */}
      {plate ? <div style={{ position: 'absolute', left: -10, right: -10, top: -6, bottom: -4, background: backing ?? 'rgb(30,27,24)', borderRadius: 18,
        boxShadow: '0 8px 22px rgba(40,30,20,0.22)' }} />
      : <div style={{ position: 'absolute', left: 30, right: 30, top: 0, bottom: 0, background: backing ?? (LOOK as any).subBacking ?? 'radial-gradient(closest-side, rgba(10,8,6,0.5), rgba(10,8,6,0.28) 60%, rgba(10,8,6,0) 100%)',
        transform: 'scale(1.25, 1.6)' }} />}
      <div style={{ position: 'relative', paddingTop: 10, fontFamily: SERIF, fontWeight: 600, fontSize: L.size, lineHeight: 1.24, color, textAlign: 'center',
        textShadow: TS }}>
        {L.lines.map((line, li) => (
          <div key={li} style={{ whiteSpace: 'nowrap' }}>
            {line.map((w, i) => {
              const key = isKey(w);
              const a = easeOut(prog(t, w.start + offset - 0.05, style === 'light' ? 0.28 : 0.14));
              const base: React.CSSProperties = { position: 'relative', display: 'inline-block', margin: '0 0.13em', color: key ? accent : color };
              if (style === 'light') {
                // свет: слово выходит из размытия и тёплого свечения; свечение гаснет за 0,4 с
                const glow = 1 - easeOut(prog(t, w.start + offset, 0.45));
                return <span key={i} style={{ ...base, opacity: a, filter: `blur(${(1 - a) * 6}px)`,
                  textShadow: `${TS === 'none' ? '' : TS + ', '}0 0 ${18 * glow}px rgba(${(LOOK as any).subGlow ?? '255,226,170'},${0.9 * glow * a})` }}>{w.w}</span>;
              }
              if (style === 'pen') {
                const ul = easeOut(prog(t, w.start + offset + 0.08, 0.4));
                return (
                  <span key={i} style={{ ...base, opacity: a, transform: `translateY(${(1 - a) * 6}px)`, fontSize: key ? `${KEY}em` : undefined, fontWeight: key ? 700 : 600 }}>
                    {w.w}
                    {key && (
                      <svg style={{ position: 'absolute', left: '-2%', bottom: -4, width: '104%', height: 10, overflow: 'visible' }} viewBox="0 0 100 10" preserveAspectRatio="none">
                        <path d="M2 6 C 30 3.5, 62 8, 98 4.5" fill="none" stroke={accent} strokeWidth={1.6} strokeLinecap="round" opacity={0.85} pathLength={1} strokeDasharray={`${clamp01(ul)} 1.02`} />
                      </svg>
                    )}
                  </span>
                );
              }
              // 'type': буквы по одной; невидимый остаток держит ширину строки (вёрстка не прыгает)
              const k = typed(w), chars = [...w.w], n = Math.round(chars.length * k);
              const cursor = w === lastTyped && Math.floor(t * 2.2) % 2 === 0;
              return (
                <span key={i} style={base}>
                  <span>{chars.slice(0, n).join('')}</span><span style={{ opacity: 0 }}>{chars.slice(n).join('')}</span>
                  {cursor && <span data-noaudit="" style={{ position: 'absolute', left: `${(n / Math.max(1, chars.length)) * 100}%`, top: '12%', width: 3, height: '76%', background: accent }} />}
                </span>
              );
            })}
          </div>
        ))}
      </div>
    </div>
  );
};
// звук: субтитрам отдельный звук не нужен (голос и есть их звук) — правило карты звуков A7
