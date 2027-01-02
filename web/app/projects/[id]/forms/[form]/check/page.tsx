import type { Metadata } from 'next';
import { words } from '@/lib/words';
import { CheckPage } from './check';

export const metadata: Metadata = { title: words.forms.check.line };

export default async function Page({ params }: PageProps<'/projects/[id]/forms/[form]/check'>) {
  const { id, form } = await params;
  return <CheckPage project={id} form={form} />;
}
