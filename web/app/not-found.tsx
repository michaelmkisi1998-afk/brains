import Link from 'next/link';
import { Gate } from '@/components/gate';
import { words } from '@/lib/words';

export default function NotFound() {
  return (
    <Gate title={words.errors.missingTitle} line={words.errors.missing} tips={false}>
      <Link href="/home">{words.errors.home}</Link>
    </Gate>
  );
}
