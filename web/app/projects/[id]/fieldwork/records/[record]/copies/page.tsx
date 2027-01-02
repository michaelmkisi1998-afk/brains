import type { Metadata } from 'next';
import { words } from '@/lib/words';
import { ComparePage } from './compare';

export const metadata: Metadata = { title: words.fieldwork.compare.title[1] };

export default async function Page({
  params,
}: PageProps<'/projects/[id]/fieldwork/records/[record]/copies'>) {
  const { id, record } = await params;
  return <ComparePage key={record} project={id} id={record} />;
}
