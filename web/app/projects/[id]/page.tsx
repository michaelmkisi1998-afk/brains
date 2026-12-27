import type { Metadata } from 'next';
import { words } from '@/lib/words';
import { Briefing } from './briefing';

export const metadata: Metadata = { title: words.project.briefing[1] };

export default async function Page({ params }: PageProps<'/projects/[id]'>) {
  return <Briefing id={(await params).id} />;
}
