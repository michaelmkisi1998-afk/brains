import { useQuery } from '@tanstack/react-query';
import { api, ask } from '@/lib/api';
import { HQ } from '@/lib/hq';

/** The projects of a person. Only the owner may ask, and the Logbook tells it. */
export const useProjects = (id: string, asked = true) =>
  useQuery({
    queryKey: [...HQ, 'person', id, 'projects'],
    queryFn: async () =>
      (
        await ask(
          api.GET('/api/v1/hq/people/{person_id}/projects', {
            params: { path: { person_id: id } },
          }),
        )
      ).items,
    enabled: asked,
  });
