import type { Metadata } from 'next';
import { notFound } from 'next/navigation';
import { isLook } from '@/lib/look';
import { words } from '@/lib/words';
import { Bring } from './bring';

export const metadata: Metadata = { title: words.upload.button[1] };

export default async function Page({ params }: PageProps<'/projects/[id]/chapters/new'>) {
  const { id } = await params;
  if (isLook(id)) notFound();
  return <Bring project={id} />;
}
