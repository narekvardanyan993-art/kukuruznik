// Точка входа крючков «Крепость» (не трогает src/Root.tsx и ../Root.tsx).
import { registerRoot } from 'remotion';
import { HookRoot } from './Root';

registerRoot(HookRoot);
