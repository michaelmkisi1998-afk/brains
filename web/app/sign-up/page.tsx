import type { Metadata } from 'next';
import { words } from '@/lib/words';
import { SignUp } from './form';

export const metadata: Metadata = { title: words.signUp.button[1] };

export default function Page() {
  return <SignUp />;
}
