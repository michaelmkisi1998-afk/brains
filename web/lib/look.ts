/**
 * The owner looks at a project through the same pages, at /projects/look~{id}. The mark is part of
 * the project's name everywhere: in addresses, in the page's memory and in calls to the API. So
 * what was looked at never mixes with one's own work, and no page has to remember the difference.
 */
const MARK = 'look~';

export const lookAt = (project: string) => MARK + project;
export const isLook = (project: string | undefined) => !!project?.startsWith(MARK);

/** Where the API answers: the real address, or the one that can only read. */
export const served = (path: string) =>
  path.replace(`/api/v1/projects/${MARK}`, '/api/look/api/v1/projects/');
