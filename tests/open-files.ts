import { inflateRawSync, inflateSync } from 'node:zlib';

/** The files inside a zip, such as a Word file, by name. Read from the list at its end. */
export function unzip(data: Buffer): Map<string, Buffer> {
  const files = new Map<string, Buffer>();
  const end = data.lastIndexOf(Buffer.from('PK\x05\x06', 'latin1'));
  let at = data.readUInt32LE(end + 16);
  for (let left = data.readUInt16LE(end + 10); left > 0; left -= 1) {
    const packed = data.readUInt16LE(at + 10);
    const size = data.readUInt32LE(at + 20);
    const name = data.readUInt16LE(at + 28);
    const start = data.readUInt32LE(at + 42);
    const from = start + 30 + data.readUInt16LE(start + 26) + data.readUInt16LE(start + 28);
    const raw = data.subarray(from, from + size);
    files.set(data.toString('utf8', at + 46, at + 46 + name), packed ? inflateRawSync(raw) : raw);
    at += 46 + name + data.readUInt16LE(at + 30) + data.readUInt16LE(at + 32);
  }
  return files;
}

/** Counts the page objects in a PDF, also those in packed streams. */
export function pdfPages(data: Buffer): number {
  const text = data.toString('latin1');
  const parts = [text.replace(/stream\r?\n[\s\S]*?endstream/g, '')];
  for (const found of text.matchAll(/\/ObjStm[\s\S]*?stream\r?\n/g)) {
    const from = found.index + found[0].length;
    const to = text.indexOf('endstream', from);
    parts.push(inflateSync(data.subarray(from, to)).toString('latin1'));
  }
  return parts.join('\n').match(/\/Type\s*\/Page\b/g)?.length ?? 0;
}
