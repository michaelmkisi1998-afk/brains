import type { Metadata } from 'next';
import { words } from '@/lib/words';
import { Engagement } from './engagement';

export const metadata: Metadata = { title: words.rules.line };

export default async function Page({ params, searchParams }: PageProps<'/projects/[id]/rules'>) {
  const { kind } = await searchParams;
  const first = kind === 'dissertation' ? 'dissertation' : 'proposal';
  return <Engagement project={(await params).id} first={first} />;
}
