import type { Metadata } from 'next';
import { words } from '@/lib/words';
import { StructurePage } from './structure';

export const metadata: Metadata = { title: words.areas.names.structure[1] };

export default async function Page({ params }: PageProps<'/projects/[id]/structure'>) {
  return <StructurePage project={(await params).id} />;
}
