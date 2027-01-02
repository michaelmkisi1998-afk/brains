import type { Sync } from './keep/sync';
import type { Vault } from './keep/vault';

/**
 * What belongs to the running program and not to a screen. Android may throw the screen away and
 * make it again while the program goes on. Opening the phone a second time would then clear away a
 * photo that is just being saved.
 */
export const once: { ready?: Promise<{ vault: Vault; sync: Sync }>; changed: () => void } = {
  changed: () => {},
};
