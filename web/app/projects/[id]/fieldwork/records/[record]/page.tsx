import type { Metadata } from 'next';
import { words } from '@/lib/words';
import { RecordPage } from './record';

export const metadata: Metadata = { title: words.fieldwork.records.name };

export default async function Page({
  params,
}: PageProps<'/projects/[id]/fieldwork/records/[record]'>) {
  const { id, record } = await params;
  return <RecordPage key={record} project={id} id={record} />;
}
