import type { Metadata } from 'next';
import { words } from '@/lib/words';
import { LoadoutPage } from './loadout';

export const metadata: Metadata = { title: words.areas.names.loadout[1] };

export default async function Page({ params }: PageProps<'/projects/[id]/forms'>) {
  return <LoadoutPage project={(await params).id} />;
}
