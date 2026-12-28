import { useQuery } from '@tanstack/react-query';
import { api, ask } from '@/lib/api';
import { HQ } from '@/lib/hq';

export const SWITCHES = [...HQ, 'switches'];

export const useSwitches = () =>
  useQuery({ queryKey: SWITCHES, queryFn: () => ask(api.GET('/api/v1/hq/switches')) });
