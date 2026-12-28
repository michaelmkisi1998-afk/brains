import type { Metadata } from 'next';
import { words } from '@/lib/words';
import { Empty } from './empty';

export const metadata: Metadata = { title: words.start.line };

export default async function Page({ params }: PageProps<'/projects/[id]/chapters/empty'>) {
  return <Empty project={(await params).id} />;
}
