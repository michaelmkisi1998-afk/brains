import type { Metadata } from 'next';
import { words } from '@/lib/words';
import { Account } from './account';

export const metadata: Metadata = { title: words.account.line };

export default function Page() {
  return <Account />;
}
