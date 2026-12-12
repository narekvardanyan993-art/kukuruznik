// B8 (12.12): «новый вид» роликов chka.am — общий тип вида и пружина «как iOS».
// Каждый вид — отдельный файл look-A…look-D.tsx: экспортирует LOOK (совместим с kit/core.tsx — те же поля) и SPEC (полное описание вида).
// Подключить выбранный вид одной правкой в kit/core.tsx:  заменить блок `export const LOOK = {…}` на  `import { LOOK } from './looks/look-B'; export { LOOK };`
import { spring, Easing } from 'remotion';

export type Shadow = [number, number, number, number]; // dx, dy, blur, alpha — слои тени: контактная, средняя, длинная рассеянная
export type LookSpec = {
  id: 'A' | 'B' | 'C' | 'D'; name: string; about: string;
  scrim: number;                                            // затемнение низа фото под плашкой (0…1)
  bg: { mode: 'blur' | 'wall' | 'dark'; dark?: number; tint?: [number, number, number]; color?: [number, number, number]; light: [number, number, number] };
  ink: string; muted: string; accent: string;
  capFont: 'serif' | 'sans'; capWeight: number; plateFont: 'serif' | 'sans';
  card: { x: number; y: number; w: number; h: number; radius: number; mat?: number; border: string; grade: { sat: number; bright: number; warm: number } };
  shadow: Shadow[];
  plate: 'hairline' | 'glass' | 'label' | 'caps';
  sub: 'serif' | 'pill' | 'wall' | 'underline';
  mark: 'circle' | 'focus' | 'dot' | 'corners';
  mark2: 'line' | 'pin' | 'leader' | 'tick';
  transition: 'light' | 'stack' | 'pan' | 'dark'; tDur: number;
  spring: { duration: number; bounce: number };            // как SwiftUI .spring(duration:bounce:) — bounce 0 = без отскока
  enter: { blur: number; scale: number; dy: number };      // появление: размытие → 0, масштаб 0,96 → 1, подъём dy px
  exitK: number;                                            // исчезновение быстрее появления: длительность × exitK
  zoom: { a: number; b: number; parallax: number };         // медленный зум по фото и параллакс фона (доля сдвига)
  sfx: 'glass' | 'ios' | 'wood' | 'drops';                  // набор звуков: content/sfx/looks/<sfx>-*.wav
};

// Пружина Apple (WWDC23 «Animate with springs»): mass 1, stiffness = (2π/duration)², damping = 4π(1−bounce)/duration
export const appleSpring = (frame: number, fps: number, s: { duration: number; bounce: number }, k = 1) => {
  const d = s.duration * k;
  return spring({ frame, fps, config: { mass: 1, stiffness: Math.pow((2 * Math.PI) / d, 2), damping: (4 * Math.PI * (1 - s.bounce)) / d, overshootClamping: s.bounce <= 0 } });
};

// тень из слоёв → CSS box-shadow (мягкая, многослойная, как у карточек iOS)
export const cssShadow = (layers: Shadow[], tint = '0,0,0') => layers.map(([x, y, b, a]) => `${x}px ${y}px ${b}px rgba(${tint},${a})`).join(', ');

// плавный разгон и торможение камеры (не линейный Ken Burns)
export const camEase = (x: number) => Easing.bezier(0.45, 0, 0.25, 1)(Math.max(0, Math.min(1, x)));
