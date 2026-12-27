import type { Metadata } from 'next';
import { words } from '@/lib/words';
import { Hq } from './hq';

export const metadata: Metadata = { title: words.hq.title };

export default function Page() {
  return <Hq />;
}
