import type { Metadata } from 'next';
import { words } from '@/lib/words';
import { ClaimsPage } from './claims';

export const metadata: Metadata = { title: words.areas.names.claims[1] };

export default async function Page({ params }: PageProps<'/projects/[id]/claims'>) {
  return <ClaimsPage project={(await params).id} />;
}
