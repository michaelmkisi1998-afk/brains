import { OneBook } from './book';

export default async function Page({ params }: PageProps<'/admin/rulebook/[whose]'>) {
  return <OneBook whose={(await params).whose} />;
}
