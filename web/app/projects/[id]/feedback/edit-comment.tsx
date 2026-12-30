'use client';

import { useQueryClient } from '@tanstack/react-query';
import { useEffect, useRef, useState } from 'react';
import { Button } from '@/components/button';
import { type Place, placeName } from '@/components/documents';
import { Area, Choice, type Errors, Field, Problems, useSend } from '@/components/form';
import { Refusal } from '@/lib/api';
import { type Comment, ordersApi, ordersKey } from '@/lib/orders';
import { words } from '@/lib/words';

const w = words.orders.form;

/** The comment, its place and the reply. With `resolve`, saving also marks it as resolved. */
export function EditComment({
  project,
  comment,
  places,
  many,
  resolve,
  done,
  close,
}: {
  project: string;
  comment: Comment;
  places: Place[];
  many: boolean;
  resolve: boolean;
  done: (text: string) => void;
  close: () => void;
}) {
  const [text, setText] = useState(comment.comment);
  const [section, setSection] = useState(comment.section_id ?? '');
  const [date, setDate] = useState(comment.received_on ?? '');
  const [reply, setReply] = useState(comment.reply ?? '');
  const store = useQueryClient();
  const box = useRef<HTMLFormElement>(null);
  const id = (field: string) => `${field}-${comment.id}`;
  useEffect(() => {
    const fields = box.current?.querySelectorAll('textarea');
    (resolve ? fields?.[1] : fields?.[0])?.focus();
  }, [resolve]);
  const needed = resolve || comment.status === 'resolved';
  const form = useSend(
    (): Errors => ({
      ...(text.trim() ? {} : { [id('comment')]: w.noComment }),
      ...(needed && !reply.trim() ? { [id('reply')]: w.noReply } : {}),
    }),
    async () => {
      const calls = ordersApi(project);
      const body = {
        comment: text.trim(),
        section_id: section || null,
        received_on: date || null,
        reply: reply.trim() || null,
      };
      try {
        await calls.change(comment.id, body, comment.row_version);
        if (resolve) await calls.settle(comment.id, true);
      } catch (problem) {
        // Changed somewhere else: the newer one is shown above, and what was typed stays here.
        if (problem instanceof Refusal && problem.status === 412) {
          await store.invalidateQueries({ queryKey: ordersKey(project) });
        }
        throw problem;
      }
      await store.invalidateQueries({ queryKey: ordersKey(project) });
      done((resolve ? words.orders.resolved : words.orders.saved)(comment.number));
    },
  );
  const sections = Object.fromEntries(places.map((one) => [one.id, placeName(one, many)]));
  return (
    <form
      ref={box}
      noValidate
      onSubmit={form.submit}
      aria-label={w.title(comment.number)}
      className="mt-4 max-w-2xl border-t border-raised pt-4"
    >
      {resolve && !comment.reply && <p className="mb-3">{w.needsReply}</p>}
      <Problems form={form} />
      <Area
        id={id('comment')}
        label={w.comment}
        maxLength={5000}
        value={text}
        onChange={(e) => setText(e.target.value)}
        error={form.errors[id('comment')]}
      />
      {places.length > 0 && (
        <Choice
          id={id('section')}
          label={<span className="font-semibold">{w.section}</span>}
          empty={words.orders.check.anySection}
          options={sections}
          value={section}
          onChange={(e) => setSection(e.target.value)}
        />
      )}
      <div className="max-w-xs">
        <Field
          id={id('date')}
          type="date"
          label={w.date}
          plain={words.optional}
          value={date}
          onChange={(e) => setDate(e.target.value)}
        />
      </div>
      <Area
        id={id('reply')}
        label={w.reply}
        hint={w.replyHint}
        maxLength={5000}
        value={reply}
        onChange={(e) => setReply(e.target.value)}
        error={form.errors[id('reply')]}
      />
      <div className="flex flex-wrap gap-2">
        <Button type="submit" label={resolve ? w.saveResolve : w.save} busy={form.busy} />
        <Button label={w.cancel} kind="quiet" onClick={close} />
      </div>
    </form>
  );
}
