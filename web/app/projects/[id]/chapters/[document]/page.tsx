import type { Metadata } from 'next';
import { words } from '@/lib/words';
import { Writing } from './writing';

export const metadata: Metadata = { title: words.editor.plain[1] };

export default async function Page({ params }: PageProps<'/projects/[id]/chapters/[document]'>) {
  const { id, document } = await params;
  return <Writing project={id} document={document} />;
}
