'use client';

import { useCallback, useEffect, useRef } from 'react';
import { Button } from '@/components/button';
import { Refusal } from '@/lib/api';
import { sourcesApi } from '@/lib/sources';
import { type Progress, pdfFaultIn, sendPdf } from '@/lib/upload';
import { words } from '@/lib/words';

const w = words.sources;
const u = words.upload;
const START: Progress = { step: 'sending', sent: 0, all: 0, waiting: false, twice: false };
const mb = (bytes: number) => (bytes / 1024 / 1024).toFixed(1);

export function pdfProblem(file: File): string | undefined {
  const fault = pdfFaultIn(file);
  return fault && (fault === 'wrongType' ? w.one.notPdf : u[fault]);
}

/** Sends the PDF and puts it with its source. Gives the reason if that did not work. */
export function usePdf(project: string) {
  const leaving = useRef<AbortController>(null);
  useEffect(() => () => leaving.current?.abort(), []);
  return useCallback(
    async (source: string, file: File, show: (now: Progress) => void) => {
      leaving.current = new AbortController();
      const { signal } = leaving.current;
      let now = START;
      show(now);
      const more = (some: Partial<Progress>) => {
        now = { ...now, ...some };
        show(now);
      };
      try {
        const end = await sendPdf(file, project, { show: more, signal });
        if ('refused' in end) return end.refused || u.refused;
        await sourcesApi(project).held(source, end.id);
        return undefined;
      } catch (error) {
        // Without words from BRAINS, the browser itself could not open the file.
        return error instanceof Refusal ? error.inFull : u.unreadable;
      }
    },
    [project],
  );
}

export function SendingPdf({ progress }: { progress: Progress }) {
  const { step, sent, all, waiting } = progress;
  return (
    <div className="mb-4 border-l-[3px] border-brass bg-raised p-3">
      <p role="status" className="font-semibold">
        {waiting ? u.lost : u.steps[step]}
      </p>
      {step === 'sending' && all > 0 && (
        <>
          <progress
            value={sent}
            max={all}
            aria-label={u.steps.sending}
            className="h-2 w-full accent-brass"
          />
          <p className="text-small text-dust">{u.sent(mb(sent), mb(all))}</p>
        </>
      )}
      <p className="text-small text-dust">{w.one.stay}</p>
    </div>
  );
}

/** An ordinary button that asks for a PDF. */
export function PdfField({
  file,
  choose,
  error,
  hint,
  label = u.choose,
  busy,
}: {
  file?: File;
  choose: (file: File) => void;
  error?: string;
  hint?: string;
  label?: string;
  busy?: boolean;
}) {
  const input = useRef<HTMLInputElement>(null);
  return (
    <div className="mb-4">
      {hint && (
        <>
          <p className="font-semibold">
            {w.form.pdf}
            <span className="text-small font-normal text-dust"> · {words.optional}</span>
          </p>
          <p id="pdf-hint" className="mb-1 text-small text-dust">
            {hint}
          </p>
        </>
      )}
      {file && (
        <p className="mb-2">
          <span className="text-dust">{u.chosen}: </span>
          <span className="font-semibold">{file.name}</span>
        </p>
      )}
      <input
        ref={input}
        type="file"
        accept=".pdf"
        aria-label={w.form.pdf}
        tabIndex={-1}
        className="sr-only"
        onChange={(e) => {
          if (e.target.files?.[0]) choose(e.target.files[0]);
          e.target.value = ''; // So that the same file can be chosen again.
        }}
      />
      <Button
        id="source-pdf"
        kind="quiet"
        label={file ? u.change : label}
        busy={busy}
        aria-describedby={
          [hint && 'pdf-hint', error && 'pdf-error'].filter(Boolean).join(' ') || undefined
        }
        onClick={() => input.current?.click()}
      />
      {error && (
        <p id="pdf-error" className="mt-2 text-small text-alert">
          <span aria-hidden="true">▲ </span>
          {error}
        </p>
      )}
    </div>
  );
}
