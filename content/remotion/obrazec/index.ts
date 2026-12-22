// Точка входа крючка 5 «По образцу» (не трогает src/Root.tsx, karta/, teatr/).
import { registerRoot } from 'remotion';
import { ObrazecRoot } from './Root';

registerRoot(ObrazecRoot);
