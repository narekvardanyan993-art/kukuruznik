// Отдельная точка входа сборки sbor (не трогает src/Root.tsx общих роликов).
import { registerRoot } from 'remotion';
import { SborRoot } from './Root';

registerRoot(SborRoot);
