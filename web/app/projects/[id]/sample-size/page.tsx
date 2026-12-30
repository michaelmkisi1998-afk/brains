import type { Metadata } from 'next';
import { words } from '@/lib/words';
import { SizePage } from './size';

export const metadata: Metadata = { title: words.areas.names.size[1] };

export default async function Page({ params }: PageProps<'/projects/[id]/sample-size'>) {
  return <SizePage project={(await params).id} />;
}
