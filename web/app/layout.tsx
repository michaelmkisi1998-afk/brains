import '@fontsource/saira/latin-400.css';
import '@fontsource/saira/latin-600.css';
import '@fontsource/saira-condensed/latin-600.css';
import '@fontsource/saira-stencil-one/latin-400.css';
import './globals.css';
import type { Metadata } from 'next';
import { headers } from 'next/headers';
import type { ReactNode } from 'react';
import { Store } from '@/components/store';
import { words } from '@/lib/words';

export const metadata: Metadata = {
  title: { default: words.brand.name, template: `%s · ${words.brand.name}` },
  description: words.brand.line,
};

export default async function Layout({ children }: { children: ReactNode }) {
  await headers(); // Each page carries its own script number (proxy.ts), so none is made in advance.
  return (
    <html lang="en">
      <body>
        <Store>{children}</Store>
      </body>
    </html>
  );
}
