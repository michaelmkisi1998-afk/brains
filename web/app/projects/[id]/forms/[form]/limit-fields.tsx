'use client';

import { useState } from 'react';
import { Choice, Field } from '@/components/form';
import { FAMILY } from '@/lib/form-change';
import type { Item } from '@/lib/form-model';
import type { Limits } from '@/lib/forms';
import { numberFrom } from '@/lib/plans';
import { words } from '@/lib/words';
import { Piece, Tick } from './words-fields';

const w = words.forms;

/** Only the limits that fit this type of answer. */
export function LimitFields({
  item: { id, type, constraints },
  edit,
}: {
  item: Item;
  edit: (next: Partial<Item>, tag?: string) => void;
}) {
  const family = FAMILY[type] ?? '';
  const limits = constraints ?? {};
  const [low = '', high = ''] = w.limit[family] ?? [];
  const put = (next: Limits, tag?: string) =>
    edit({ constraints: { ...limits, ...next } }, tag && `${tag}-${id}`);
  const names =
    family === 'text' ? (['min_length', 'max_length'] as const) : (['min', 'max'] as const);
  const dated = family === 'date' || family === 'time';
  return (
    <Piece of={w.limits} id="limits">
      <div className="grid gap-x-4 sm:grid-cols-2">
        {names.map((name, n) => {
          const label = `${n ? high : low}${family === 'rating' ? '' : ` (${words.optional})`}`;
          const value = limits[name] ?? undefined;
          return dated ? (
            <Field
              key={name}
              id={`limit-${name}`}
              label={label}
              type={family}
              value={typeof value === 'string' ? value : ''}
              onChange={(e) => put({ [name]: e.target.value || undefined }, name)}
            />
          ) : (
            <NumberField
              key={`${name}-${family}`}
              id={`limit-${name}`}
              label={label}
              whole={type !== 'decimal'}
              least={family === 'number' || family === 'rating' ? undefined : 0}
              value={typeof value === 'number' ? value : undefined}
              put={(next) => put({ [name]: next }, name)}
            />
          );
        })}
      </div>
      {family === 'date' && (
        <Tick
          id="not-future"
          label={w.notFuture}
          checked={!!limits.not_future}
          onChange={(not_future) => put({ not_future })}
        />
      )}
      {family === 'text' && (
        <Choice
          id="format"
          label={<span className="font-semibold">{w.format}</span>}
          options={w.formats}
          value={limits.format ?? ''}
          onChange={(e) =>
            put({ format: (e.target.value || undefined) as Limits['format'] | undefined })
          }
        />
      )}
    </Piece>
  );
}

/** Keeps what is typed until it is a number. Only then the form changes. */
export function NumberField({
  id,
  label,
  whole = false,
  least,
  value,
  put,
}: {
  id: string;
  label: string;
  whole?: boolean;
  least?: number;
  value: number | undefined;
  put: (value: number | undefined) => void;
}) {
  const [typed, setTyped] = useState(value === undefined ? '' : String(value));
  const [seen, setSeen] = useState(value);
  if (seen !== value) {
    setSeen(value);
    setTyped(value === undefined ? '' : String(value));
  }
  const read = (text: string): number | undefined | null => {
    if (!text.trim()) return undefined;
    const n = numberFrom(text);
    const fits =
      Number.isFinite(n) &&
      Math.abs(n) <= Number.MAX_SAFE_INTEGER &&
      (!whole || Number.isInteger(n)) &&
      (least === undefined || n >= least);
    return fits ? n : null;
  };
  return (
    <Field
      id={id}
      label={label}
      inputMode={whole ? 'numeric' : 'decimal'}
      autoComplete="off"
      value={typed}
      onChange={(e) => {
        const text = e.target.value;
        setTyped(text);
        const next = read(text);
        if (next === null) return;
        setSeen(next);
        put(next);
      }}
      error={read(typed) === null ? (whole ? w.notWhole : w.notNumber) : undefined}
    />
  );
}
