'use client';

import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { type ReactNode, useState } from 'react';
import { Refusal } from '@/lib/api';
import { Sounds } from './sounds';

export function Store({ children }: { children: ReactNode }) {
  const [client] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: {
            // Ask again only when no answer came from BRAINS itself, not when it refused.
            retry: (times, error) =>
              times < 2 &&
              error instanceof Refusal &&
              (error.type === 'offline' || error.type === 'no_answer'),
          },
        },
      }),
  );
  return (
    <QueryClientProvider client={client}>
      <Sounds />
      {children}
    </QueryClientProvider>
  );
}
