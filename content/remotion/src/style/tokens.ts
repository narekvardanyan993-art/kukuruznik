// Монтажёр, шаг 2 (Duet B, 19.12): СТИЛЬ-ТОКЕНЫ студии — один файл на все ролики. Правило П64 книги docs/STUDIO-RULES.md.
// Всё, чем ролики похожи друг на друга (цвет, шрифт, линия, движение, безопасный кадр, громкость звука), берётся отсюда.
// Ролик отличается только board.json. Новый цвет в сценах — красный гейт style_tokens (tools/studio_gates.py).
//
// Между метками STYLE:begin / STYLE:end — чистый JSON: его читают гейты на Python и тесты. Порог контраста — в том же JSON.
// Палитра — решение советника 19.12 21:20: бумага #F3EAD8 и тёмно-сепийная тушь, один токен. ink2 0,65 (§7 STUDIO: ≥ 4,5:1).
// Выход 60 к/с, ВСЁ движение плавно, каждый кадр — без «двоек» и ступенек (Нарек 20.12: «как будто 5 к/с»): twosFps = fps.
// Вход элемента 0,25–0,45 с, кривая «быстрый старт — мягкая посадка» (ease.out, экспонента), переход 0,3–0,5 с, сдвиги и масштаб 10–30 %.
export const STYLE =
// STYLE:begin
{
  "version": "style-1",
  "color": {
    "paper": "#F3EAD8",
    "paper2": "#f8f1e2",
    "ink": "#1f1813",
    "ink2": "rgba(31,24,19,0.65)",
    "accent": "#8E3B2E",
    "marker": "rgba(233,196,92,0.62)",
    "shadow": "rgba(31,24,19,0.15)"
  },
  "tech": {
    "roughStroke": "#000"
  },
  "contrast": {
    "ink": 7.0,
    "ink2": 4.5,
    "accent": 4.5
  },
  "font": {
    "sans": "\"Chka Sans\", \"Noto Sans Armenian\", \"Noto Sans\", Arial, sans-serif",
    "serif": "\"Chka Serif\", \"Noto Serif Armenian\", \"Noto Serif\", Georgia, serif",
    "size": { "credit": 26, "label": 34, "small": 40, "body": 56, "title": 64, "motto": 104, "hero": 190 },
    "weight": { "credit": 500, "label": 700, "title": 700, "hero": 900 }
  },
  "stroke": { "hand": 4.5, "minor": 3, "major": 7, "accent": 7, "arrow": 6, "cross": 8, "marker": 14 },
  "motion": {
    "fps": 60,
    "twosFps": 60,
    "firstEvent": 0.3,
    "appear": [0.25, 0.45],
    "transition": [0.3, 0.5],
    "moveMin": 0.10,
    "transitionMax": 0.5,
    "ease": { "out": [0.16, 1.0, 0.3, 1.0], "inOut": [0.65, 0.0, 0.35, 1.0] }
  },
  "safe": { "x0": 110, "x1": 970, "y0": 270, "y1": 1440, "btnY0": 820, "btnX1": 840 },
  "frame": { "w": 1080, "h": 1920 },
  "sound": {
    "voiceLufs": -14.0,
    "truePeak": -1.0,
    "sfxUnderVoiceDb": 9.0,
    "sfxFadeIn": 0.02,
    "sfxLowpass": 6500,
    "musicUnderVoiceDb": -8.0,
    "ambienceDb": -24.0
  }
}
// STYLE:end
  ;

// Совместимость с временными токенами Duet A (scenes/draw.ts, TOK): те же имена — замена одной строкой импорта.
export const TOK = {
  paper: STYLE.color.paper,
  paper2: STYLE.color.paper2,
  ink: STYLE.color.ink,
  ink2: STYLE.color.ink2,
  accent: STYLE.color.accent,
  marker: STYLE.color.marker,
  shadow: STYLE.color.shadow,
  sans: STYLE.font.sans,
  serif: STYLE.font.serif,
  hand: STYLE.stroke.hand,
  twosFps: STYLE.motion.twosFps,
};
export type Style = typeof STYLE;
