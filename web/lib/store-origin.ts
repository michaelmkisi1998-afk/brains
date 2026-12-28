/** Where browsers reach the file store. Null if it is not set, and then no picture can load. */
export function storeOrigin(env: Record<string, string | undefined> = process.env): string | null {
  const address = env.BRAINS_FILES_PUBLIC_URL || env.BRAINS_FILES_URL;
  if (!address || !URL.canParse(address)) return null;
  const { origin, protocol } = new URL(address);
  return protocol === 'https:' || protocol === 'http:' ? origin : null;
}
