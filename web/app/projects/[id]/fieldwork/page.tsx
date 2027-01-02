import type { Metadata } from 'next';
import { words } from '@/lib/words';
import { TeamPage } from './team';

export const metadata: Metadata = { title: words.areas.names.deployment[1] };

export default async function Page({ params }: PageProps<'/projects/[id]/fieldwork'>) {
  return <TeamPage project={(await params).id} />;
}
