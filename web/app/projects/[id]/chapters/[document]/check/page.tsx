import type { Metadata } from 'next';
import { words } from '@/lib/words';
import { Check } from './check';

export const metadata: Metadata = { title: words.check.title };

export default async function Page({
  params,
}: PageProps<'/projects/[id]/chapters/[document]/check'>) {
  const { id, document } = await params;
  return <Check project={id} document={document} />;
}
