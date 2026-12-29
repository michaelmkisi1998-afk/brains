'use client';

import { useQuery } from '@tanstack/react-query';
import { myService, rankName, serviceKey } from '@/lib/missions';
import { words } from '@/lib/words';

const w = words.missions;

export function Rank() {
  const { data } = useQuery({ queryKey: serviceKey, queryFn: myService, staleTime: 0 });
  if (!data) return null;
  const { finished, rank, next_rank, next_at } = data;
  return (
    <>
      <p className="font-stencil text-heading">{rankName(rank)}</p>
      <p>{w.count(finished)}</p>
      {next_rank && next_at && <p>{w.next(next_at - finished, rankName(next_rank))}</p>}
      <p className="mt-2 text-small text-dust">{w.private}</p>
    </>
  );
}
