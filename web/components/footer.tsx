import Link from 'next/link';
import { words } from '@/lib/words';
import { BattleControls } from './world';

const w = words.footer;
const LINK = 'inline-flex min-h-12 items-center px-2 text-small';

export function Footer({ help = false }: { help?: boolean }) {
  return (
    <footer className="flex flex-wrap justify-between gap-x-4 bg-panel px-4">
      <nav aria-label={w.label} className="-mx-2 flex flex-wrap gap-x-4">
        {help && (
          <Link href="/help" className={LINK}>
            {w.help}
          </Link>
        )}
        <Link href="/privacy" className={LINK}>
          {w.privacy}
        </Link>
        <Link href="/credits" className={LINK}>
          {words.credits.link}
        </Link>
      </nav>
      <div className="-mx-2 flex flex-wrap gap-x-4">
        <BattleControls />
      </div>
    </footer>
  );
}
