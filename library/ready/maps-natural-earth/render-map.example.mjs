// Пример: карта региона в стиле бумаги (SVG). node render-map.mjs countries-10m.json out.svg
import fs from 'node:fs';
import {geoMercator, geoPath, geoGraticule10, geoBounds} from 'd3-geo';
import {feature} from 'topojson-client';
const [,, src, out] = process.argv;
const topo = JSON.parse(fs.readFileSync(src, 'utf8'));
// берём только страны, чьи границы пересекают окно (иначе крупные полигоны заливают весь кадр)
const near = (f) => { const [[x0,y0],[x1,y1]] = geoBounds(f); return x0 < 52 && x1 > 36 && y0 < 46 && y1 > 36 && x1 - x0 < 180; };
const countries = feature(topo, topo.objects.countries).features.filter(near);
const W = 1080, H = 1080;
const box = {type: 'Feature', geometry: {type: 'Polygon', coordinates: [[[39,38],[39,43.8],[49,43.8],[49,38],[39,38]]]}};
const proj = geoMercator().fitExtent([[40,40],[W-40,H-40]], box);
const path = geoPath(proj);
const focus = '051'; // ISO 3166 numeric: Армения
const cities = [['Ереван',44.51,40.18,1],['Гюмри',43.85,40.79,-1],['Ванадзор',44.49,40.81,1]]; // 4-й элемент: подпись справа (1) или слева (-1)
const route = {type:'LineString', coordinates: cities.map(c=>[c[1],c[2]])};
let s = `<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}">`;
s += `<rect width="100%" height="100%" fill="#F3EAD8"/>`;
s += `<path d="${path(geoGraticule10())}" fill="none" stroke="#1f1813" stroke-opacity="0.08"/>`;
for (const f of countries) {
  const d = path(f); if (!d) continue;
  s += `<path d="${d}" fill="${f.id===focus?'#8E3B2E':'#E6D9BF'}" fill-opacity="${f.id===focus?0.85:1}" stroke="#1f1813" stroke-width="1.2" stroke-linejoin="round"/>`;
}
s += `<path d="${path(route)}" fill="none" stroke="#1f1813" stroke-width="4" stroke-dasharray="14 10" stroke-linecap="round"/>`;
for (const [n,x,y,side] of cities) { const [px,py]=proj([x,y]); s += `<circle cx="${px}" cy="${py}" r="9" fill="#F3EAD8" stroke="#1f1813" stroke-width="4"/><text x="${px+16*side}" y="${py-12}" text-anchor="${side>0?'start':'end'}" font-family="serif" font-size="34" fill="#1f1813">${n}</text>`; }
s += `</svg>`;
fs.writeFileSync(out, s);
