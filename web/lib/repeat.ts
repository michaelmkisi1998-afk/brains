/**
 * One key for one request. Asking again with the same answers, as after a lost connection, gives
 * the same key, so the server does it once. Other answers get a new key.
 */
export function sameKey() {
  let last = '';
  let key = '';
  return (...answers: unknown[]) => {
    const now = JSON.stringify(answers);
    if (now !== last) [last, key] = [now, crypto.randomUUID()];
    return key;
  };
}
