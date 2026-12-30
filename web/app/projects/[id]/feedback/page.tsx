import type { Metadata } from 'next';
import { words } from '@/lib/words';
import { OrdersPage } from './orders';

export const metadata: Metadata = { title: words.areas.names.orders[1] };

export default async function Page({ params }: PageProps<'/projects/[id]/feedback'>) {
  return <OrdersPage project={(await params).id} />;
}
