import { api, ask } from './api';
import type { components } from './api-types';
import type { Block, Paragraph, Run } from './blocks';

type S = components['schemas'];
export type Solution = S['ProposalShown'];
export type SolutionLine = S['ProposalLine'];
export type Change = S['ChangeShown'];
type Content = Record<string, unknown>;

const ALL = '/api/v1/projects/{project_id}/solutions';
const ONE = `${ALL}/{solution_id}` as const;

export function solutionApi(project: string, id: string) {
  const path = { project_id: project, solution_id: id };
  return {
    show: () => ask(api.GET(ONE, { params: { path } })),
    approve: () => ask(api.POST(`${ONE}/approve`, { params: { path } })),
    reject: (reason: string) =>
      ask(api.POST(`${ONE}/reject`, { params: { path }, body: { reason } })),
    undo: (anyway: boolean) => ask(api.POST(`${ONE}/undo`, { params: { path }, body: { anyway } })),
    edit: (change: string, after: Content) =>
      ask(
        api.PUT(`${ONE}/changes/{change_id}`, {
          params: { path: { ...path, change_id: change } },
          body: { after },
        }),
      ),
  };
}

export type About = { issue_id: string } | { feedback_item_id: string };
export const everySolution = async (project: string, about: About) =>
  (await ask(api.GET(ALL, { params: { path: { project_id: project }, query: about } }))).items;

/** Asks for a solution. The server gives the same one if it is being made or waits for a decision. */
export const solveIssue = (project: string, issue: string) =>
  ask(
    api.POST('/api/v1/projects/{project_id}/issues/{issue_id}/solution', {
      params: { path: { project_id: project, issue_id: issue } },
    }),
  );
export const solveComment = (project: string, document: string, comment: string) =>
  ask(
    api.POST('/api/v1/projects/{project_id}/documents/{document_id}/orders/{comment_id}/solution', {
      params: { path: { project_id: project, document_id: document, comment_id: comment } },
    }),
  );

export const solutionKey = (project: string, id: string) =>
  ['projects', project, 'solutions', id] as const;
export const solutionPath = (project: string, id: string, document?: string) =>
  `/projects/${project}/solutions/${id}${document ? `?document=${document}` : ''}`;

/** The status in words also tells an approval that was undone. */
export const stateOf = ({ status, can_undo, kind }: SolutionLine) =>
  status === 'applied' && !can_undo && kind !== 'undo' ? 'undone' : status;

// What is inside a change

const line = (text: string): Paragraph => ({ kind: 'paragraph', runs: [{ text }] }) as Paragraph;

/** The text of a part or a reply, or nothing for a section, which has paragraphs. */
export function textIn(content: Content | null): string | undefined {
  const text = content?.content ?? content?.reply;
  return typeof text === 'string' ? text : undefined;
}

export function blocksIn(content: Content | null): Block[] {
  if (Array.isArray(content?.blocks)) return content.blocks as Block[];
  return (textIn(content) ?? '')
    .split('\n')
    .filter((text) => text.trim())
    .map(line);
}

export const nowIn = ({ edited_after, after }: Change): Content => edited_after ?? after;

const look = ({ text: _, ...rest }: Run) => JSON.stringify(rest);

/** Neighbours with the same look are one run. */
const joined = (runs: Run[]) =>
  runs.reduce<Run[]>((all, run) => {
    const last = all.at(-1);
    if (last && look(last) === look(run))
      all[all.length - 1] = { ...last, text: last.text + run.text };
    else all.push(run);
    return all;
  }, []);

/** New words in old runs: what stays the same keeps its bold and italic. */
export function retype(runs: Run[], text: string): Run[] {
  const old = runs.map((run) => run.text).join('');
  if (old === text) return runs;
  let start = 0;
  while (start < old.length && start < text.length && old[start] === text[start]) start++;
  let end = 0;
  while (
    end < Math.min(old.length, text.length) - start &&
    old[old.length - 1 - end] === text[text.length - 1 - end]
  ) {
    end++;
  }
  const cut = (from: number, to: number) => {
    let at = 0;
    return runs.flatMap((run) => {
      const begin = at;
      at += run.text.length;
      const some = run.text.slice(Math.max(0, from - begin), Math.max(0, to - begin));
      return some ? [{ ...run, text: some }] : [];
    });
  };
  // A citation stays only whole, as on the server. What is left of one is ordinary words.
  const sides = [...cut(0, start), null, ...cut(old.length - end, old.length)];
  const wordsOf = (some: (Run | null)[], id: string) =>
    some.map((run) => (run?.cite?.id === id ? run.text : '')).join('');
  const whole = (run: Run) =>
    !run.cite || wordsOf(sides, run.cite.id) === wordsOf(runs, run.cite.id)
      ? run
      : { ...run, cite: null };
  const [head, tail] = [cut(0, start).map(whole), cut(old.length - end, old.length).map(whole)];
  const middle = text.slice(start, text.length - end);
  if (!middle) return joined([...head, ...tail]);
  const last = head.at(-1);
  // What is typed beside a citation is never a part of it, or it would go with the next new look.
  if (last?.cite) return joined([...head, { ...last, text: middle, cite: null }, ...tail]);
  if (last) return joined([...head.slice(0, -1), { ...last, text: last.text + middle }, ...tail]);
  const [first, ...rest] = tail;
  if (first?.cite) return [{ ...first, text: middle, cite: null }, ...tail];
  if (first) return [{ ...first, text: middle + first.text }, ...rest];
  return [{ ...runs[0], text: middle, ...(runs[0]?.cite ? { cite: null } : {}) } as Run];
}

/** The whole content again, with other words in some paragraphs. An emptied one is taken out. */
export function rewrite(content: Content, texts: Record<number, string>): Content {
  if (!Array.isArray(content.blocks)) {
    return { ...content, ['reply' in content ? 'reply' : 'content']: texts[0] };
  }
  const blocks = (content.blocks as Block[]).flatMap((block, n) => {
    const text = texts[n];
    if (text === undefined || block.kind !== 'paragraph') return [block];
    return text.trim() ? [{ ...block, runs: retype(block.runs, text) }] : [];
  });
  return { ...content, blocks };
}
