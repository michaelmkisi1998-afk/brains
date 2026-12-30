import type { Metadata } from 'next';
import { words } from '@/lib/words';
import { ChaptersPage } from './chapters';

export const metadata: Metadata = { title: words.areas.names.dossier[1] };

export default async function Page({ params }: PageProps<'/projects/[id]/chapters'>) {
  return <ChaptersPage project={(await params).id} />;
}
