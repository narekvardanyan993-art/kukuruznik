// icons-1612: отдельная точка входа превью иконок (не трогает src/Root.tsx роликов).
import { registerRoot } from 'remotion';
import { PreviewRoot } from './PreviewRoot';

registerRoot(PreviewRoot);
