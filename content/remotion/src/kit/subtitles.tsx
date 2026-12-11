// kit (A6): субтитры в такт голосу. Слова из content/vo/<имя>-words.json ({w, start, end}) — каждое проявляется в момент,
// когда его произносят; фраза — строкой до ~24 знаков (не больше двух строк), держится до конца последнего слова + 0,25 с.
// Ключевое слово (keywords — основы слов) — охрой и с подчёркиванием, которое рисуется пером. Шрифт — Noto Serif Armenian.
// Безопасная зона TikTok: x 110–840 (справа кнопки), y по умолчанию 1180 (над подписью аккаунта).
import React from 'react';
import { useCurrentFrame, useVideoConfig } from 'remotion';
import { SERIF, INK_LIGHT, ACCENT, clamp01, easeOut, prog } from './core';

export type Word = { w: string; start: number; end: number };
type Props = { words: Word[]; offset?: number; keywords?: string[]; y?: number; size?: number; color?: string; accent?: string; maxChars?: number; from?: number; to?: number };

const norm = (s: string) => s.toLowerCase().replace(/[։,՝՞՜.!?«»"“”…()\-–—]/g, '');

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

export const Subtitles: React.FC<Props> = ({ words, offset = 0, keywords = [], y = 1180, size = 54, color = INK_LIGHT, accent = ACCENT, maxChars = 24, from = -1e9, to = 1e9 }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = f / fps;
  const ph = phrasesOf(words.filter((w) => w.start + offset >= from - 0.01 && w.start + offset < to), maxChars);
  const cur = ph.find((p) => t >= p[0].start + offset - 0.08 && t <= p[p.length - 1].end + offset + 0.25);
  if (!cur) return null;
  const tEnd = cur[cur.length - 1].end + offset + 0.25;
  const out = 1 - prog(t, tEnd - 0.12, 0.12);
  const keys = keywords.map(norm);
  return (
    <div style={{ position: 'absolute', isolation: 'isolate', left: 110, width: 730, top: y, textAlign: 'center', fontFamily: SERIF, fontWeight: 600, fontSize: size,
      lineHeight: 1.22, color, opacity: out, textShadow: '0 2px 3px rgba(0,0,0,0.6)' }}>
      {/* размыв туши под строкой: читается и на белом небе, и на тёмной стене */}
      <div style={{ position: 'absolute', left: 40, right: 40, top: 6, bottom: 4, background: 'rgba(18,12,8,0.55)', borderRadius: 60, boxShadow: '0 0 46px 34px rgba(18,12,8,0.5)' }} />
      <div style={{ position: 'relative' }}>
      {cur.map((w, i) => {
        const a = easeOut(prog(t, w.start + offset - 0.04, 0.16));
        const isKey = keys.some((k) => k && norm(w.w).includes(k));
        const ul = easeOut(prog(t, w.start + offset + 0.05, 0.3));
        return (
          <span key={i} style={{ position: 'relative', display: 'inline-block', margin: '0 0.14em', opacity: a,
            transform: `translateY(${(1 - a) * 8}px)`, color: isKey ? accent : color, fontWeight: isKey ? 800 : 600 }}>
            {w.w}
            {isKey && (
              <svg style={{ position: 'absolute', left: '-4%', bottom: -6, width: '108%', height: 12, overflow: 'visible' }} viewBox="0 0 100 12" preserveAspectRatio="none">
                <path d="M2 7 C 30 3, 60 10, 98 5" fill="none" stroke={accent} strokeWidth={3.2} strokeLinecap="round" pathLength={1} strokeDasharray={`${clamp01(ul)} 1.02`} />
              </svg>
            )}
          </span>
        );
      })}
      </div>
    </div>
  );
};
// звук: субтитрам отдельный звук не нужен (голос и есть их звук) — правило карты звуков A7
