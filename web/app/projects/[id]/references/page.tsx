import type { Metadata } from 'next';
import { words } from '@/lib/words';
import { SourcesPage } from './library';

export const metadata: Metadata = { title: words.areas.names.sources[1] };

export default async function Page({ params }: PageProps<'/projects/[id]/references'>) {
  return <SourcesPage project={(await params).id} />;
}
