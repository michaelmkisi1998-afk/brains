import type { Metadata } from 'next';
import { words } from '@/lib/words';
import { Bring } from './bring';

export const metadata: Metadata = { title: words.upload.button[1] };

export default async function Page({ params }: PageProps<'/projects/[id]/chapters/new'>) {
  return <Bring project={(await params).id} />;
}
