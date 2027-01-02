/** The areas of a project that exist, and the tab that each one sits under. */
const PATHS = {
  briefing: '',
  structure: '/structure',
  plan: '/analysis-plan',
  size: '/sample-size',
  rules: '/rules',
  dossier: '/chapters',
  sources: '/references',
  claims: '/claims',
  recon: '/audit',
  inspection: '/mock-exam',
  orders: '/feedback',
  loadout: '/forms',
  deployment: '/fieldwork',
  extraction: '/exports',
} as const;
export type Area = keyof typeof PATHS;

/** The first area of a tab is the one that the tab opens. */
type Tab = [Area, ...Area[]];
export const TABS: [Tab, ...Tab[]] = [
  ['briefing', 'structure', 'plan', 'size', 'rules'],
  ['dossier', 'sources', 'claims'],
  ['recon', 'inspection', 'orders'],
  ['loadout', 'deployment'],
  ['extraction'],
];

/** These work on one document at a time, so the choice goes along from one to the next. */
const ONE_DOCUMENT: Area[] = ['claims', 'recon', 'inspection', 'orders', 'extraction'];

export const areaPath = (project: string, area: Area, document?: string | null) =>
  `/projects/${project}${PATHS[area]}${document && ONE_DOCUMENT.includes(area) ? `?document=${document}` : ''}`;

/** Nothing for a page that is not inside a project. */
export function whereIn(
  path: string,
): { project: string; area: Area; document?: string } | undefined {
  const [, first, project, part = '', inside = ''] = path.split('/');
  if (first !== 'projects' || !project || project === 'new') return undefined;
  if (part === 'solutions') return { project, area: 'recon' };
  const found = (Object.keys(PATHS) as Area[]).find((area) => PATHS[area] === (part && `/${part}`));
  const document = part === 'chapters' && inside.length > 30 ? inside : undefined;
  return { project, area: found ?? 'briefing', document };
}

export const tabOf = (area: Area) => TABS.find((tab) => tab.includes(area)) ?? TABS[0];
