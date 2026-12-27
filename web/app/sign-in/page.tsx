import type { Metadata } from 'next';
import { words } from '@/lib/words';
import { SignIn } from './form';

export const metadata: Metadata = { title: words.signIn.button[1] };

export default function Page() {
  return <SignIn />;
}
