/** "2,5" and "2.5" are the same, and "10,000" is ten thousand. Nothing typed is not a number. */
export function numberFrom(typed: string): number {
  const text = typed.trim().replace(/%$/, '').trim();
  if (!text) return Number.NaN;
  const thousands = /^[-+]?[1-9]\d{0,2}(,\d{3})+(\.\d+)?$/.test(text);
  return Number(thousands ? text.replaceAll(',', '') : text.replace(',', '.'));
}
