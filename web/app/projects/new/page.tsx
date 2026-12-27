import type { Metadata } from 'next';
import { words } from '@/lib/words';
import { Launch } from './form';

export const metadata: Metadata = { title: words.launch.button[1] };

export default async function Page({ searchParams }: PageProps<'/projects/new'>) {
  const { start } = await searchParams;
  return <Launch start={typeof start === 'string' ? start : ''} />;
}
