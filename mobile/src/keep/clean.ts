/**
 * Takes out what a camera or a recorder wrote into a file: the place, the time and the phone. The
 * picture and the sound themselves stay as they are.
 *
 * Only parts that are known to be needed are kept, so something new is dropped and not missed. A
 * file that cannot be cleaned this way is refused.
 */

export type MediaType = 'jpeg' | 'png' | 'webp' | 'm4a' | '3gp' | 'mp3' | 'wav' | 'amr';
export type Clean = { type: MediaType; bytes: Uint8Array };

export class CannotClean extends Error {}

export function clean(bytes: Uint8Array): Clean {
  try {
    const type = typeOf(bytes);
    return { type, bytes: HOW[type](bytes) };
  } catch (error) {
    if (error instanceof CannotClean) throw error;
    throw new CannotClean('This file ends too early'); // A place outside the file was read.
  }
}

const HOW: Record<MediaType, (b: Uint8Array) => Uint8Array> = {
  ...{ jpeg, png, webp, mp3, wav },
  ...{ m4a: boxes, '3gp': boxes, amr },
};

function typeOf(b: Uint8Array): MediaType {
  if (b[0] === 0xff && b[1] === 0xd8 && b[2] === 0xff) return 'jpeg';
  if (word(b, 1, 3) === 'PNG') return 'png';
  if (word(b, 0) === 'RIFF' && word(b, 8) === 'WEBP') return 'webp';
  if (word(b, 0) === 'RIFF' && word(b, 8) === 'WAVE') return 'wav';
  if (word(b, 0, 5) === '#!AMR') return 'amr';
  if (word(b, 0, 3) === 'ID3') return 'mp3';
  // Without a layer it is AAC, which BRAINS does not take.
  if (b[0] === 0xff && (b[1] ?? 0) >= 0xe0 && ((b[1] ?? 0) & 0x06) !== 0) return 'mp3';
  if (word(b, 4) === 'ftyp') {
    const brand = word(b, 8);
    if (/^3g(p[456]|[rs]6)$/.test(brand)) return '3gp';
    if (/^(M4[AB] |mp4[12]|isom|iso[2456])$/.test(brand)) return 'm4a';
  }
  throw new CannotClean('This type of file cannot be cleaned');
}

const word = (b: Uint8Array, at: number, letters = 4) =>
  String.fromCharCode(...b.subarray(at, at + letters));
const view = (b: Uint8Array) => new DataView(b.buffer, b.byteOffset, b.byteLength);

function joined(parts: Uint8Array[]): Uint8Array {
  const out = new Uint8Array(parts.reduce((sum, part) => sum + part.length, 0));
  let at = 0;
  for (const part of parts) {
    out.set(part, at);
    at += part.length;
  }
  return out;
}

/** The part from `at` to `end`, which must lie inside the file. */
function cut(b: Uint8Array, at: number, end: number): Uint8Array {
  if (end < at || end > b.length) throw new CannotClean('This file is broken');
  return b.subarray(at, end);
}

// JPEG

/** Frames, tables and scans. Everything else is a note of some kind. */
const isPicture = (marker: number) =>
  (marker >= 0xc0 && marker <= 0xcf) || (marker >= 0xda && marker <= 0xdd);

/** Stops at the end of the picture: phones hide a second picture, a film or notes after it. */
function jpeg(b: Uint8Array): Uint8Array {
  const parts: Uint8Array[] = [];
  let turned = 1;
  let at = 2;
  for (;;) {
    if (b[at] !== 0xff) throw new CannotClean('This photo is broken');
    while (b[at + 1] === 0xff) at += 1;
    const marker = b[at + 1] ?? 0;
    if (marker === 0xd9) break;
    const end = at + 2 + view(b).getUint16(at + 2);
    const part = cut(b, at, end);
    if (marker === 0xe1 && word(b, at + 4) === 'Exif') turned = turn(b.subarray(at + 10, end));
    // Adobe's note says how the colours are written, and holds nothing else.
    const colours = marker === 0xee && word(b, at + 4, 5) === 'Adobe' && part.length === 16;
    if (isPicture(marker) || colours) parts.push(part);
    at = end;
    if (marker !== 0xda) continue;
    while (at < b.length && !(b[at] === 0xff && !isInsideScan(b[at + 1]))) at += 1;
    parts.push(cut(b, end, at));
  }
  const start = [new Uint8Array([0xff, 0xd8]), ...(turned > 1 ? [turnNote(turned)] : [])];
  return joined([...start, ...parts, new Uint8Array([0xff, 0xd9])]);
}

const isInsideScan = (next = 0xd9) => next === 0 || (next >= 0xd0 && next <= 0xd7);

/** Which way is up. Without it, many photos would lie on their side. */
function turn(exif: Uint8Array): number {
  try {
    const v = view(exif);
    const small = word(exif, 0, 2) === 'II';
    const at = v.getUint32(4, small);
    for (let n = 0; n < v.getUint16(at, small); n++) {
      const entry = at + 2 + n * 12;
      if (v.getUint16(entry, small) !== 0x0112) continue;
      const found = v.getUint16(entry + 8, small);
      return found >= 1 && found <= 8 ? found : 1;
    }
  } catch {
    // Broken notes are dropped like the others.
  }
  return 1;
}

/** Exif notes that hold only which way is up. */
const turnNote = (way: number) =>
  new Uint8Array([
    ...[0xff, 0xe1, 0, 34, 0x45, 0x78, 0x69, 0x66, 0, 0, 0x4d, 0x4d, 0, 42, 0, 0, 0, 8],
    ...[0, 1, 0x01, 0x12, 0, 3, 0, 0, 0, 1, 0, way, 0, 0, 0, 0, 0, 0],
  ]);

// PNG and WebP

const PNG_PARTS = ['IHDR', 'PLTE', 'tRNS', 'gAMA', 'cHRM', 'sRGB', 'sBIT', 'bKGD', 'IDAT', 'IEND'];

function png(b: Uint8Array): Uint8Array {
  const parts = [cut(b, 0, 8)];
  for (let at = 8, name = ''; name !== 'IEND'; ) {
    name = word(b, at + 4);
    const end = at + 12 + view(b).getUint32(at);
    if (PNG_PARTS.includes(name)) parts.push(cut(b, at, end));
    at = end;
  }
  return joined(parts);
}

/** The named parts of a RIFF file, with the length in front put right. */
function riff(b: Uint8Array, keep: string[]): Uint8Array {
  const parts: Uint8Array[] = [];
  const whole = Math.min(b.length, 8 + view(b).getUint32(4, true));
  for (let at = 12; at + 8 <= whole; ) {
    const size = view(b).getUint32(at + 4, true);
    if (keep.includes(word(b, at))) {
      const part = new Uint8Array(8 + size + (size % 2));
      part.set(cut(b, at, at + 8 + size));
      parts.push(part);
    }
    at += 8 + size + (size % 2);
  }
  const out = joined([b.slice(0, 12), ...parts]);
  view(out).setUint32(4, out.length - 8, true);
  return out;
}

function webp(b: Uint8Array): Uint8Array {
  const out = riff(b, ['VP8 ', 'VP8L', 'VP8X', 'ALPH']);
  const first = word(out, 12);
  if (first === 'VP8X') {
    const flags = view(out).getUint8(20);
    if (flags & 0x02) throw new CannotClean('A moving picture cannot be cleaned');
    out[20] = flags & 0x10; // Only "it can be seen through" is still true.
  }
  return out;
}

// Sound

function wav(b: Uint8Array): Uint8Array {
  return riff(b, ['fmt ', 'fact', 'data']);
}

/**
 * Only the frames of a sound, moved together, from `from` on. `frame` gives how long the one at a
 * place is, and `note` how long the note there is; 0 if there is none. Anything else is refused, and
 * a last frame that was cut short is left out.
 */
function frames(
  b: Uint8Array,
  from: number,
  frame: (b: Uint8Array, at: number) => number,
  note: (b: Uint8Array, at: number) => number = () => 0,
): Uint8Array {
  const out = b.slice();
  let to = from;
  let last = 0;
  // One that was cut short reaches into the notes behind it, and would carry them along.
  const end = () => {
    for (let at = to - last; at < to; at++)
      if (out[at] && note(out, at)) {
        to -= last;
        break;
      }
    last = 0;
  };
  for (let at = from; at < b.length; ) {
    const size = frame(b, at);
    if (at + size > b.length) break;
    if (size) {
      out.copyWithin(to, at, at + size);
      to += size;
      last = size;
      at += size;
      continue;
    }
    end();
    const skip = note(b, at);
    if (!skip) throw new CannotClean('This sound cannot be cleaned');
    at += skip;
  }
  end();
  if (to === from) throw new CannotClean('This sound cannot be cleaned');
  return out.slice(0, to);
}

function mp3(b: Uint8Array): Uint8Array {
  return frames(b, 0, mp3Frame, mp3Note);
}

const RATES = [32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320];
const LOW_RATES = [8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160];

function mp3Frame(b: Uint8Array, at: number): number {
  const [sync, kind = 0, how = 0] = b.subarray(at, at + 3);
  // Eleven bits that are all 1, and then layer 3.
  if (sync !== 0xff || (kind & 0xe6) !== 0xe2) return 0;
  const version = (kind >> 3) & 3; // 3 is MPEG 1, 2 is MPEG 2, 0 is MPEG 2.5.
  const rate = (version === 3 ? RATES : LOW_RATES)[(how >> 4) - 1];
  const speed = [44_100, 48_000, 32_000][(how >> 2) & 3];
  if (version === 1 || !rate || !speed) return 0;
  const [bytes, slower] = version === 3 ? [144, 1] : [72, version === 2 ? 2 : 4];
  return Math.floor((bytes * rate * 1000 * slower) / speed) + ((how >> 1) & 1);
}

/** ID3, APE and Lyrics3, which may stand before, between and after the sound. Or a zero. */
function mp3Note(b: Uint8Array, at: number): number {
  if (b[at] === 0) return 1;
  if (word(b, at, 3) === 'TAG') return 128;
  if (word(b, at, 3) === 'ID3') {
    const size = [6, 7, 8, 9].reduce((sum, n) => sum * 128 + ((b[at + n] ?? 0) & 0x7f), 0);
    return 10 + size + ((b[at + 5] ?? 0) & 0x10 ? 10 : 0);
  }
  if (word(b, at, 8) === 'APETAGEX')
    return 32 + ((b[at + 23] ?? 0) & 0x20 ? view(b).getUint32(at + 12, true) : 0);
  if (word(b, at, 11) !== 'LYRICSBEGIN') return 0;
  let end = at + 11;
  while (end < b.length && !['LYRICSEND', 'LYRICS200'].includes(word(b, end, 9))) end += 1;
  return end + 9 - at;
}

/** How long each kind of frame is, with its first byte. */
const AMR = [13, 14, 16, 18, 20, 21, 27, 32, 6, 0, 0, 0, 0, 0, 0, 1];
const AMR_WIDE = [18, 24, 33, 37, 41, 47, 51, 59, 61, 6, 0, 0, 0, 0, 1, 1];

function amr(b: Uint8Array): Uint8Array {
  const wide = word(b, 0, 9) === '#!AMR-WB\n';
  if (!wide && word(b, 0, 6) !== '#!AMR\n') throw new CannotClean('This sound cannot be cleaned');
  const sizes = wide ? AMR_WIDE : AMR;
  return frames(b, wide ? 9 : 6, (_, at) => {
    const first = b[at] ?? 0;
    return first & 0x83 ? 0 : (sizes[first >> 3] ?? 0);
  });
}

const TOP = ['ftyp', 'moov', 'mdat', 'moof', 'sidx', 'mfra'];
const INSIDE: Record<string, string[]> = {
  moov: ['mvhd', 'trak', 'mvex'],
  trak: ['tkhd', 'mdia', 'edts', 'tref'],
  mdia: ['mdhd', 'hdlr', 'minf'],
};
const CLOCKS = ['mvhd', 'tkhd', 'mdhd'];

/**
 * M4A and 3GP. The sound is found by its distance from the start, so nothing may move: what is not
 * needed is overwritten with zeros and named "free", which means empty space.
 */
function boxes(b: Uint8Array): Uint8Array {
  const out = b.slice();
  const found = { tracks: 0, sounds: 0 };
  walk(out, 0, out.length, TOP, found);
  // Text, places and pictures can each have a track of their own.
  if (!found.sounds || found.sounds !== found.tracks)
    throw new CannotClean('Only a sound can be cleaned');
  return out;
}

type Found = { tracks: number; sounds: number };
function walk(b: Uint8Array, from: number, to: number, keep: string[], found: Found): void {
  for (let at = from; at < to; ) {
    const v = view(b);
    const short = v.getUint32(at);
    const head = short === 1 ? 16 : 8;
    const size = short === 1 ? Number(v.getBigUint64(at + 8)) : short || to - at;
    const end = at + size;
    if (size < head || end > to) throw new CannotClean('This sound is broken');
    const name = word(b, at + 4);
    if (!keep.includes(name)) {
      b.set([0x66, 0x72, 0x65, 0x65], at + 4);
      b.fill(0, at + head, end);
    } else if (CLOCKS.includes(name)) {
      // When it was made and changed. In version 1 each of them is twice as long.
      b.fill(0, at + head + 4, at + head + 4 + (b[at + head] === 1 ? 16 : 8));
    } else if (name === 'trak') {
      found.tracks += 1;
    } else if (name === 'hdlr') {
      if (word(b, at + head + 8) !== 'soun') throw new CannotClean('Only a sound can be cleaned');
      found.sounds += 1;
      b.fill(0, at + head + 12, end); // Whoever made it, and the name that they gave it.
    }
    const inside = INSIDE[name];
    if (inside && keep.includes(name)) walk(b, at + head, end, inside, found);
    at = end;
  }
}
