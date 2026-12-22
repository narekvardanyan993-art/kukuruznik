// Отдельная точка входа приёма «живая карта» (не трогает src/Root.tsx общих роликов).
import { registerRoot } from 'remotion';
import { KartaRoot } from './Root';

registerRoot(KartaRoot);
