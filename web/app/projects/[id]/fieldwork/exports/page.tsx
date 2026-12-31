import type { Metadata } from 'next';
import { words } from '@/lib/words';
import { RecordExportsPage } from './record-exports';

export const metadata: Metadata = { title: words.fieldwork.parts.exports[1] };

export default async function Page({ params }: PageProps<'/projects/[id]/fieldwork/exports'>) {
  return <RecordExportsPage project={(await params).id} />;
}
