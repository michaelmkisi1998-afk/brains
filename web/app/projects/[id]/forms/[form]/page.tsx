import type { Metadata } from 'next';
import { words } from '@/lib/words';
import { FormPage } from './open-form';

export const metadata: Metadata = { title: words.areas.names.loadout[1] };

export default async function Page({ params }: PageProps<'/projects/[id]/forms/[form]'>) {
  const { id, form } = await params;
  return <FormPage project={id} form={form} />;
}
