import { useQuery } from '@tanstack/react-query';
import { api, ask } from './api';
import type { components } from './api-types';

export type Notices = components['schemas']['Notices'];

const MINUTE = 60_000;

/** What HQ tells everyone, also before signing in. No page ever waits for it. */
export function useNotices(enabled = true) {
  return useQuery({
    queryKey: ['notices'],
    queryFn: () => ask(api.GET('/api/v1/notices')),
    staleTime: MINUTE,
    refetchInterval: enabled && 5 * MINUTE,
    enabled,
  });
}

const PLACE = 'brains-tips';

/** Tips stay on the device, so that a page that is still loading has one to show at once. */
export function keepTips(tips: string[]) {
  try {
    localStorage.setItem(PLACE, JSON.stringify(tips));
  } catch {
    // A browser that keeps nothing still shows them while it is open.
  }
}

export function keptTips(): string[] {
  try {
    const kept: unknown = JSON.parse(localStorage.getItem(PLACE) ?? '[]');
    return Array.isArray(kept) ? kept.filter((one) => typeof one === 'string') : [];
  } catch {
    return [];
  }
}
