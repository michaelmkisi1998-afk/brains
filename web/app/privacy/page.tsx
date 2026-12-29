import type { Metadata } from 'next';
import Link from 'next/link';
import { words } from '@/lib/words';

const w = words.privacy;
export const metadata: Metadata = { title: w.title };

/** Open to everyone, also before signing up. */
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
        {w.parts.map((part) => (
          <section key={part.title} className="mt-8">
            <h2>{part.title}</h2>
            {part.body.map((text) => (
              <p key={text} className="mt-3">
                {text}
              </p>
            ))}
          </section>
        ))}
        <p className="mt-10 border-t border-raised pt-4">
          <Link href="/home" className="inline-flex min-h-12 items-center">
            {w.home}
          </Link>
        </p>
      </main>
    </div>
  );
}
