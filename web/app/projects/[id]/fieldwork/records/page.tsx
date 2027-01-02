import type { Metadata } from 'next';
import { words } from '@/lib/words';
import { RecordsPage } from './records';

export const metadata: Metadata = { title: words.fieldwork.parts.records[1] };

export default async function Page({ params }: PageProps<'/projects/[id]/fieldwork/records'>) {
  return <RecordsPage project={(await params).id} />;
}
