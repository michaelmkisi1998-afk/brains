import type { Metadata } from 'next';
import { words } from '@/lib/words';
import { Help } from './help';

export const metadata: Metadata = { title: words.help.title };

export default function Page() {
  return <Help />;
}
