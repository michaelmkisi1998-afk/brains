'use client';

import { useRef, useState } from 'react';
import { Button } from '@/components/button';
import { words } from '@/lib/words';

const w = words.upload;

/** A place to drop a file, and an ordinary button that does the same. */
export function DropArea({
  file,
  choose,
  error,
}: {
  file?: File;
  choose: (file: File) => void;
  error?: string;
}) {
  const input = useRef<HTMLInputElement>(null);
  const [over, setOver] = useState(false);
  const take = (files: FileList | null) => {
    if (files?.[0]) choose(files[0]);
  };
  return (
    // biome-ignore lint/a11y/noStaticElementInteractions: dropping is extra. The button does the same.
    <div
      onDragOver={(e) => {
        e.preventDefault();
        setOver(true);
      }}
      onDragLeave={() => setOver(false)}
      onDrop={(e) => {
        e.preventDefault();
        setOver(false);
        take(e.dataTransfer.files);
      }}
      className={`mb-6 border-2 border-dashed p-6 text-center sm:p-10 ${over ? 'border-brass bg-raised' : error ? 'border-alert' : 'border-line bg-panel'}`}
    >
      {file ? (
        <p className="mb-3">
          <span className="text-dust">{w.chosen}: </span>
          <span className="font-semibold">{file.name}</span>
        </p>
      ) : (
        <p className="mb-3 max-sm:hidden">
          {w.drop}
          <span className="block text-dust">{w.or}</span>
        </p>
      )}
      <input
        ref={input}
        type="file"
        accept=".docx,.pdf"
        aria-label={w.choose}
        tabIndex={-1}
        className="sr-only"
        onChange={(e) => {
          take(e.target.files);
          e.target.value = ''; // So that the same file can be chosen again.
        }}
      />
      <Button
        id="file"
        kind="quiet"
        label={file ? w.change : w.choose}
        aria-describedby={error ? 'file-types file-error' : 'file-types'}
        onClick={() => input.current?.click()}
      />
      {error && (
        <p id="file-error" role="alert" className="mt-3 text-alert">
          <span aria-hidden="true">▲ </span>
          {error}
        </p>
      )}
      <p id="file-types" className="mt-3 text-small text-dust">
        {w.types}
      </p>
    </div>
  );
}
