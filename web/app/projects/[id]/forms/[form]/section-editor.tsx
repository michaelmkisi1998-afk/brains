'use client';

import { before, editPart, type Part, putWords } from '@/lib/form-model';
import { words } from '@/lib/words';
import type { Bench } from './bench';
import { RuleEditor } from './rule-editor';
import { WordsFields } from './words-fields';

const w = words.forms;

export function SectionEditor({
  model,
  change,
  tools,
  section: { id, title, relevance },
}: Bench & { section: Part }) {
  return (
    <>
      <WordsFields
        id="section-title"
        label={w.sectionTitle}
        languages={model.languages}
        most={500}
        value={title}
        put={(language, text) =>
          change(
            (now) =>
              editPart(now, id, (one) => ({ ...one, title: putWords(one.title, language, text) })),
            `title-${id}-${language}`,
          )
        }
      />
      {tools && (
        <RuleEditor
          model={model}
          rule={relevance ?? undefined}
          from={before(model, id)}
          put={(rule, tag) =>
            change(
              (now) => editPart(now, id, (one) => ({ ...one, relevance: rule })),
              tag && `${tag}-${id}`,
            )
          }
        />
      )}
    </>
  );
}
