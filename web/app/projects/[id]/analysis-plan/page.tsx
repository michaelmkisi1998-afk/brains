import type { Metadata } from 'next';
import { words } from '@/lib/words';
import { PlanPage } from './plan';

export const metadata: Metadata = { title: words.areas.names.plan[1] };

export default async function Page({ params }: PageProps<'/projects/[id]/analysis-plan'>) {
  return <PlanPage project={(await params).id} />;
}
