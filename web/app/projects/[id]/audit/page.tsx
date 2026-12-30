import type { Metadata } from 'next';
import { words } from '@/lib/words';
import { ReconPage } from './recon';

export const metadata: Metadata = { title: words.areas.names.recon[1] };

export default async function Page({ params }: PageProps<'/projects/[id]/audit'>) {
  return <ReconPage project={(await params).id} />;
}
