'use client';

import { useQuery } from '@tanstack/react-query';
import type { ReactNode } from 'react';
import { api, ask } from '@/lib/api';
import { words } from '@/lib/words';

export const aiKey = ['ai'] as const;

/** Why the AI cannot be asked now, in plain words. Nothing if it can, or if we do not know. */
export function useAiStop(): string | undefined {
  const { data } = useQuery({
    queryKey: aiKey,
    queryFn: () => ask(api.GET('/api/v1/me/ai')),
    staleTime: 30_000,
  });
  if (!data || (data.ready && data.used_percent < 100)) return undefined;
  return data.used_percent >= 100 ? words.ai.used : words.ai.off;
}

/** The button that asks the AI, or the reason why there is none today. */
export function NeedsAi({ children }: { children: ReactNode }) {
  const stop = useAiStop();
  if (!stop) return children;
  return (
    <p className="max-w-prose border-l-[3px] border-brass bg-panel p-3">
      <span className="font-semibold">{words.ai.title}</span> {stop}
    </p>
  );
}
