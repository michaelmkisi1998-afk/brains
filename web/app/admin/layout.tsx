import type { ReactNode } from 'react';
import { Hq } from './hq';

export default function Layout({ children }: { children: ReactNode }) {
  return <Hq>{children}</Hq>;
}
