import type { Metadata } from 'next';
import { words } from '@/lib/words';
import { InspectionPage } from './inspection';

export const metadata: Metadata = { title: words.areas.names.inspection[1] };

export default async function Page({ params }: PageProps<'/projects/[id]/mock-exam'>) {
  return <InspectionPage project={(await params).id} />;
}
