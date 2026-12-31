import { createContext, use } from 'react';
import type { Phone } from '../keep/ports';
import type { Outcome } from '../keep/sync';
import type { Vault } from '../keep/vault';

export type Place = { name: 'home' | 'join' | 'attention' } | { name: 'form'; draft: string };

/** What every screen of an open app shares. */
export type Base = {
  phone: Phone;
  vault: Vault;
  /** Counts up whenever something on the phone changed, so that lists read again. */
  turn: number;
  changed: () => void;
  go: (place: Place) => void;
  sync: () => void;
  syncing: boolean;
  /** How the last sync ended. "failed" is a fault of this app. */
  outcome: Outcome | 'failed' | null;
};
export const BaseContext = createContext<Base | null>(null);
export function useBase(): Base {
  const base = use(BaseContext);
  if (!base) throw new Error('Outside the base');
  return base;
}
