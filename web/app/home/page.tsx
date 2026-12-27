import type { Metadata } from 'next';
import { words } from '@/lib/words';
import { Home } from './home';

export const metadata: Metadata = { title: words.frame.home[1] };

export default function Page() {
  return <Home />;
}
