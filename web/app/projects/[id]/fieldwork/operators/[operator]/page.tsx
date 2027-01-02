import type { Metadata } from 'next';
import { words } from '@/lib/words';
import { OperatorPage } from './operator';

export const metadata: Metadata = { title: words.fieldwork.team.title[1] };

export default async function Page({
  params,
}: PageProps<'/projects/[id]/fieldwork/operators/[operator]'>) {
  const { id, operator } = await params;
  return <OperatorPage key={operator} project={id} id={operator} />;
}
