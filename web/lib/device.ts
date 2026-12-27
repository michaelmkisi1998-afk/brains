const BROWSERS: [RegExp, string][] = [
  [/Edg\//, 'Edge'],
  [/OPR\//, 'Opera'],
  [/SamsungBrowser\//, 'Samsung Internet'],
  [/Firefox\//, 'Firefox'],
  [/(Chrome|CriOS)\//, 'Chrome'],
  [/Safari\//, 'Safari'],
];
const SYSTEMS: [RegExp, string][] = [
  [/Android/, 'Android'],
  [/iPhone|iPad/, 'iPhone or iPad'],
  [/Windows/, 'Windows'],
  [/Mac OS X/, 'Mac'],
  [/Linux/, 'Linux'],
];

/** "Chrome, Windows", from what the browser says about itself. It can be faked. */
export function describeDevice(agent: string | null | undefined): string | undefined {
  if (!agent) return undefined;
  const found = [BROWSERS, SYSTEMS].map((list) => list.find(([test]) => test.test(agent))?.[1]);
  return found.filter(Boolean).join(', ') || undefined;
}
