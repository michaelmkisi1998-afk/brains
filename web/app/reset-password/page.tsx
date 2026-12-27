import type { Metadata } from 'next';
import { words } from '@/lib/words';
import { ResetPassword } from './form';

export const metadata: Metadata = { title: words.reset.line };

export default function Page() {
  return <ResetPassword />;
}
