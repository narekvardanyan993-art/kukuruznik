// A16: раскладки кадра (имена — как в сцене: "layout": "table|kinetic|split"; композиции layout-<имя> в Root.tsx)
export { Table } from './Table';
export { Kinetic } from './Kinetic';
export { Split } from './Split';
export const LAYOUTS = ['table', 'kinetic', 'split'] as const;
