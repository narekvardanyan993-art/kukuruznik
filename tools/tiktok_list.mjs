// Время публикации у строки ролика (KEY) в списке TikTok Studio; '' — строки нет или время в ней ещё не загрузилось.
export function whenFromLines(lines, key) {
  const i = lines.findIndex(l => l.includes(key));
  if (i < 0) return '';
  let j = lines.findIndex((l, k) => k > i && /^\d{1,2}:\d\d$/.test(l));
  if (j < 0) j = lines.length;
  return (lines.slice(i, j).join(' ').match(/\d{1,2} [а-яa-z]+\.?,? \d\d:\d\d.{0,24}/i) || [''])[0];
}
