import type { Metadata } from 'next';
import { words } from '@/lib/words';
import { ConfirmEmail } from './form';

export const metadata: Metadata = { title: words.confirm.title };

export default function Page() {
  return <ConfirmEmail />;
}
