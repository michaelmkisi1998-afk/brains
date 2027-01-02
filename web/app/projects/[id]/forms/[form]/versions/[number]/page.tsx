import type { Metadata } from 'next';
import { words } from '@/lib/words';
import { VersionPage } from './version';

export const metadata: Metadata = { title: words.forms.versions[0] };

export default async function Page({
  params,
}: PageProps<'/projects/[id]/forms/[form]/versions/[number]'>) {
  const { id, form, number } = await params;
  return <VersionPage project={id} form={form} number={Number(number)} />;
}
