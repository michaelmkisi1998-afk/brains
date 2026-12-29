import type { Metadata } from 'next';
import { notFound } from 'next/navigation';
import { isLook } from '@/lib/look';
import { words } from '@/lib/words';
import { Empty } from './empty';

export const metadata: Metadata = { title: words.start.line };

export default async function Page({ params }: PageProps<'/projects/[id]/chapters/empty'>) {
  const { id } = await params;
  if (isLook(id)) notFound();
  return <Empty project={id} />;
}
