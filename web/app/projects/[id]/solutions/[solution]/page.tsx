import type { Metadata } from 'next';
import { words } from '@/lib/words';
import { SolutionPage } from './review';

export const metadata: Metadata = { title: words.solution.title };

export default async function Page({ params }: PageProps<'/projects/[id]/solutions/[solution]'>) {
  const { id, solution } = await params;
  return <SolutionPage project={id} id={solution} />;
}
