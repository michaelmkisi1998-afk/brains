import { Fragment, type ReactNode } from 'react';
import { type Block, pictureAt } from '@/lib/blocks';
import type { MarkedRun } from '@/lib/word-diff';
import { words } from '@/lib/words';

const w = words.paper;

/** White paper means output: nothing military on it, and nothing moving over it. */
export function Blocks({
  blocks,
  project,
  page: before = null,
  pages = false,
  differs,
  note = w.different,
  after,
}: {
  blocks: Block[];
  project: string;
  /** The page of what stands above, so that a new page is marked once. */
  page?: number | null;
  pages?: boolean;
  differs?: (block: Block) => boolean;
  /** What stands above a block that differs. */
  note?: string;
  after?: (block: Block, at: number) => ReactNode;
}) {
  let page = before;
  return blocks.map((block, at) => {
    const turned = pages && !!block.page && block.page !== page;
    page = block.page ?? page;
    const shown = <One block={block} project={project} />;
    return (
      // biome-ignore lint/suspicious/noArrayIndexKey: blocks have no names, and this list is only read.
      <Fragment key={at}>
        {turned && block.page && <PageMark page={block.page} />}
        {differs?.(block) ? (
          <div className="differs">
            <span className="note">{note}</span>
            {shown}
          </div>
        ) : (
          shown
        )}
        {after?.(block, at)}
      </Fragment>
    );
  });
}

export const PageMark = ({ page }: { page: number }) => (
  <p className="page-mark note">{w.page(page)}</p>
);

function One({ block, project }: { block: Block; project: string }) {
  switch (block.kind) {
    case 'paragraph':
      return (
        <p data-layout={block.layout} data-marker={block.marker ?? undefined}>
          {block.runs.map((run, n) => (
            // biome-ignore lint/suspicious/noArrayIndexKey: runs have no names, and this list is only read.
            <Words key={n} run={run} />
          ))}
        </p>
      );
    case 'figure':
      return (
        <figure>
          {/* biome-ignore lint/performance/noImgElement: private, behind a link that lasts minutes. */}
          <img
            src={pictureAt(project, block.picture)}
            alt={block.caption || w.picture}
            loading="lazy"
            style={{ width: `${block.width_cm}cm` }}
          />
          {block.caption && <figcaption>{block.caption}</figcaption>}
        </figure>
      );
    case 'table':
      return (
        // biome-ignore lint/a11y/noNoninteractiveTabindex: a wide table must scroll by keyboard too.
        <section className="wide" tabIndex={0} aria-label={block.caption || words.tools.inTable}>
          <table>
            {block.caption && <caption>{block.caption}</caption>}
            <tbody>
              {block.rows.map((row, y) => (
                // biome-ignore lint/suspicious/noArrayIndexKey: rows have no names, and this list is only read.
                <tr key={y}>
                  {row.map((cell, x) => {
                    const Tag = y < block.header_rows ? 'th' : 'td';
                    return (
                      <Tag
                        // biome-ignore lint/suspicious/noArrayIndexKey: as above.
                        key={x}
                        colSpan={cell.across}
                        rowSpan={cell.down}
                        data-unsure={cell.unsure ? '' : undefined}
                        title={cell.unsure ? words.unsure : undefined}
                      >
                        {cell.text}
                      </Tag>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      );
    case 'contents':
      return <div data-kept="">{w.lists[block.of]}</div>;
  }
}

/** Marked by a line as well as a colour, and named for a screen reader. */
const CHANGED = { gone: 'del', new: 'ins' } as const;

function Words({ run }: { run: MarkedRun }) {
  let shown: ReactNode = run.text;
  if (run.bold) shown = <strong>{shown}</strong>;
  if (run.italic) shown = <em>{shown}</em>;
  if (run.underline) shown = <u>{shown}</u>;
  if (run.raised) shown = <sup>{shown}</sup>;
  if (run.lowered) shown = <sub>{shown}</sub>;
  if (run.unsure) {
    shown = (
      <mark data-unsure="" title={words.unsure}>
        {shown}
      </mark>
    );
  }
  if (!run.mark) return shown;
  const Tag = CHANGED[run.mark];
  return <Tag>{shown}</Tag>;
}
