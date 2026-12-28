import type { Metadata } from 'next';
import { words } from '@/lib/words';
import { Extraction } from './extraction';

export const metadata: Metadata = { title: words.exports.line };

export default async function Page({ params, searchParams }: PageProps<'/projects/[id]/exports'>) {
  const { document } = await searchParams;
  return (
    <Extraction
      project={(await params).id}
      first={typeof document === 'string' ? document : undefined}
    />
  );
}
