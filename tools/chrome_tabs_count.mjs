// Замер вкладок рабочего Chrome 9222 (/json/list, только type=page). Печатает: число и URL-ы.
const l = await (await fetch('http://127.0.0.1:9222/json/list')).json();
const p = l.filter((t) => t.type === 'page');
console.log(p.length, p.map((t) => t.url.slice(0, 50)).join(' | '));
