import { OnePerson } from './person';

export default async function Page({ params }: PageProps<'/admin/people/[id]'>) {
  return <OnePerson id={(await params).id} />;
}
