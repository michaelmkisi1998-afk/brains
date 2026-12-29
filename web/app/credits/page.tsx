import type { Metadata } from 'next';
import Link from 'next/link';
import { words } from '@/lib/words';

const w = words.credits;
export const metadata: Metadata = { title: w.title };

/** Open to everyone, because the artists' licences ask for it. */
export default function Page() {
  return (
    <div className="mx-auto max-w-2xl px-4 py-8">
      <header className="mb-6">
        <p className="font-stencil text-heading">{words.brand.name}</p>
        <p className="text-small text-dust">{words.brand.line}</p>
      </header>
      <main id="content">
        <h1>{w.title}</h1>
        <p className="text-dust">{w.line}</p>
        <p className="mt-6">
          {w.licenceNote}{' '}
          <a href="https://creativecommons.org/licenses/by/4.0/" rel="license">
            {w.licence}
          </a>
        </p>
        <ul className="mt-6 border-t border-raised">
          {w.works.map(({ what, name, by, at, changed }) => (
            <li key={at} className="border-b border-raised py-3">
              <p>
                <span className="font-semibold">{what}: </span>
                <a href={at}>{name ? `${name}, ${by}` : by}</a>
              </p>
              <p className="text-small text-dust">
                {w.changed}: {changed}
              </p>
            </li>
          ))}
        </ul>
        <p className="mt-6">{w.rest}</p>
        <p className="mt-10 border-t border-raised pt-4">
          <Link href="/home" className="inline-flex min-h-12 items-center">
            {words.privacy.home}
          </Link>
        </p>
      </main>
    </div>
  );
}
