import sharp from 'sharp';
import { describe, expect, it } from 'vitest';
import { CannotClean, clean } from './clean';

/** A real picture by a real encoder, with the notes that a phone writes. Dodoma is at 6.17 south. */
const PLACE = {
  IFD0: { Make: 'Invented', Model: 'Handset 9000', DateTime: '2026:12:31 08:00:00' },
  IFD3: { GPSLatitudeRef: 'S', GPSLatitude: '6/1 10/1 23/1', GPSLongitude: '35/1 44/1 21/1' },
};
const XMP =
  '<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">' +
  '<rdf:Description rdf:about="" xmlns:exif="http://ns.adobe.com/exif/1.0/" exif:GPSLatitude="6,10.38S"/>' +
  '</rdf:RDF></x:xmpmeta>';
const NOTES = ['Invented', 'Handset', '2026:12:31', 'GPSLatitude', 'Exif\0\0II', 'adobe:ns'];

const scene = () => {
  const pixels = Buffer.alloc(64 * 48 * 3, 0).map((_, n) => (n * 37) % 251);
  return sharp(pixels, { raw: { width: 64, height: 48, channels: 3 } });
};
const withNotes = () => scene().withExif(PLACE).withXmp(XMP);
const pixels = (bytes: Uint8Array) => sharp(bytes).raw().toBuffer();
const holds = (bytes: Uint8Array, text: string) => Buffer.from(bytes).includes(text, 0, 'latin1');
const ascii = (text: string) => new Uint8Array(Buffer.from(text, 'latin1'));

describe('photos', () => {
  it.each([
    ['jpeg', () => withNotes().jpeg()],
    ['jpeg in several passes', () => withNotes().jpeg({ progressive: true })],
    ['png', () => withNotes().png()],
    ['webp', () => withNotes().webp()],
    ['webp without loss', () => withNotes().webp({ lossless: true })],
  ])('takes the place, the time and the phone out of a %s', async (_, make) => {
    const before = new Uint8Array(await make().toBuffer());
    const notes = await sharp(before).metadata();
    expect(notes.exif?.includes('Handset 9000')).toBe(true);
    expect(notes.xmp?.includes('GPSLatitude')).toBe(true);
    // The place as Exif writes it: 6, 10 and 23, each over 1.
    const place = Buffer.from([6, 0, 0, 0, 1, 0, 0, 0, 10, 0, 0, 0, 1, 0, 0, 0, 23, 0, 0, 0]);
    expect(Buffer.from(before).includes(place)).toBe(true);

    const { bytes } = clean(before);
    const after = await sharp(bytes).metadata();
    expect([after.exif, after.xmp, after.iptc, after.icc]).toEqual([
      undefined,
      undefined,
      undefined,
      undefined,
    ]);
    expect(Buffer.from(bytes).includes(place)).toBe(false);
    for (const note of NOTES) expect(holds(bytes, note)).toBe(false);
    expect(await pixels(bytes)).toEqual(await pixels(before));
    expect(clean(bytes).bytes).toEqual(bytes);
  });

  it('keeps which way is up', async () => {
    const plain = new Uint8Array(await scene().jpeg().toBuffer());
    const { bytes } = clean(turnedBy(6, plain));
    expect((await sharp(bytes).metadata()).orientation).toBe(6);
    expect(bytes.length).toBe(clean(plain).bytes.length + 36);
  });

  it('cuts off what stands after the picture', async () => {
    const plain = new Uint8Array(await scene().jpeg().toBuffer());
    const hidden = Buffer.concat([plain, ascii('SEFT 2026:12:31 a film with a place in it')]);
    expect(clean(new Uint8Array(hidden)).bytes).toEqual(clean(plain).bytes);
    const picture = new Uint8Array(await scene().png().toBuffer());
    expect(clean(new Uint8Array(Buffer.concat([picture, ascii('GPS')]))).bytes).toEqual(
      clean(picture).bytes,
    );
  });

  it('refuses what it cannot clean', async () => {
    const jpeg = new Uint8Array(await withNotes().jpeg().toBuffer());
    const moving = await sharp(Buffer.alloc(8 * 16 * 3).fill(200, 8 * 8 * 3), {
      raw: { width: 8, height: 16, channels: 3, pageHeight: 8 },
    })
      .webp()
      .toBuffer();
    for (const bytes of [
      ascii(''),
      ascii('%PDF-1.7'),
      ascii('PK\x03\x04 a Word file'),
      ascii('\0\0\0\x18ftypheic\0\0\0\0mif1heic'),
      ascii('OggS a voice note'),
      jpeg.slice(0, 40),
      jpeg.slice(0, jpeg.length - 300),
      new Uint8Array(moving),
    ])
      expect(() => clean(bytes)).toThrow(CannotClean);
  });
});

/** A camera's note, in the letter order of Intel, that the picture lies on its side. */
function turnedBy(way: number, jpeg: Uint8Array): Uint8Array {
  const tiff = [0x49, 0x49, 42, 0, 8, 0, 0, 0, 1, 0, 0x12, 1, 3, 0, 1, 0, 0, 0, way, 0, 0, 0];
  const note = [0xff, 0xe1, 0, 34, ...ascii('Exif\0\0'), ...tiff, 0, 0, 0, 0];
  return new Uint8Array([...jpeg.slice(0, 2), ...note, ...jpeg.slice(2)]);
}

describe('sound', () => {
  const box = (name: string, ...inside: Uint8Array[]) => {
    const body = Buffer.concat(inside);
    const head = Buffer.alloc(8);
    head.writeUInt32BE(body.length + 8);
    head.write(name, 4, 'latin1');
    return new Uint8Array(Buffer.concat([head, body]));
  };
  const clock = (name: string) => box(name, ascii('\0\0\0\0MADECHNGmore'));
  const made = (brand: string, kind = 'soun') =>
    new Uint8Array(
      Buffer.concat([
        box('ftyp', ascii(`${brand}\0\0\0\0`)),
        box(
          'moov',
          clock('mvhd'),
          box(
            'trak',
            clock('tkhd'),
            box(
              'mdia',
              clock('mdhd'),
              box('hdlr', ascii(`12345678${kind}manufacturerHandset of Asha\0`)),
            ),
          ),
          box('udta', box('\xa9xyz', ascii('-06.1730+035.7419/'))),
          box('meta', ascii('com.android.model Handset 9000')),
        ),
        box('mdat', ascii('the voice')),
      ]),
    );

  it.each([
    ['M4A ', 'm4a'],
    ['3gp4', '3gp'],
  ])('takes the place and the times out of a %s, and moves nothing', (brand, type) => {
    const before = made(brand);
    const done = clean(before);
    expect(done.type).toBe(type);
    expect(done.bytes.length).toBe(before.length);
    for (const note of ['+035', 'Handset', 'Asha', 'manufact', 'MADE', 'CHNG'])
      expect([holds(before, note), holds(done.bytes, note)]).toEqual([true, false]);
    const voice = Buffer.from(before).indexOf('the voice');
    expect(Buffer.from(done.bytes).indexOf('the voice')).toBe(voice);
    expect(holds(done.bytes, 'more')).toBe(true);
  });

  it('refuses a film', () => {
    expect(() => clean(made('isom', 'vide'))).toThrow(CannotClean);
  });

  it.each(['text', 'meta', 'sbtl', 'hint', 'soun\0text'])(
    'refuses a track that is not sound: %s',
    (kind) => {
      const [first = '', second] = kind.split('\0');
      const track = (name: string) =>
        box(
          'trak',
          box('mdia', box('hdlr', ascii(`\0\0\0\0\0\0\0\0${name}\0\0\0\0\0\0\0\0\0\0\0\0`))),
        );
      const tracks = [first, second].filter((one) => one !== undefined).map((one) => track(one));
      const file = [box('ftyp', ascii('M4A \0\0\0\0')), box('moov', ...tracks), box('mdat')];
      expect(() => clean(new Uint8Array(Buffer.concat(file)))).toThrow(CannotClean);
    },
  );

  it('refuses a sound file without a track, or with one that does not say what it is', () => {
    for (const inside of [[], [box('trak', box('mdia'))]]) {
      const file = [box('ftyp', ascii('M4A \0\0\0\0')), box('moov', ...inside)];
      expect(() => clean(new Uint8Array(Buffer.concat(file)))).toThrow(CannotClean);
    }
  });

  /** 128 kbit/s at 44.1 kHz: 417 bytes, or 418 with the filling byte. */
  const frame = (fill = 7, padded = 0) =>
    new Uint8Array([0xff, 0xfb, 0x90 + padded * 2, 0, ...Array(413 + padded).fill(fill)]);
  const all = (...parts: Uint8Array[]) => new Uint8Array(Buffer.concat(parts));
  const id3 = (text: string, foot = false) =>
    all(
      ascii(`ID3\x04\0${foot ? '\x10' : '\0'}\0\0\0${String.fromCharCode(text.length)}${text}`),
      foot ? ascii(`3DI\x04\0\x10\0\0\0${String.fromCharCode(text.length)}`) : ascii(''),
    );
  const ape = (text: string) => {
    const mark = (flags: number) => {
      const b = Buffer.alloc(32);
      b.write('APETAGEX', 'latin1');
      b.writeUInt32LE(2000, 8);
      b.writeUInt32LE(text.length + 32, 12);
      b.writeUInt32LE(1, 16);
      b.writeUInt32LE(flags, 20);
      return b;
    };
    return all(mark(0xa0000000), ascii(text), mark(0x80000000));
  };
  const lyrics = 'IND0000200LYR00010Dodoma2026';
  const TAGS: [string, Uint8Array][] = [
    ['ID3v1', ascii('TAGDodoma2026'.padEnd(128, ' '))],
    ['ID3v2.4 with a foot', id3('Dodoma2026', true)],
    ['Lyrics3 v1', ascii('LYRICSBEGINDodoma2026LYRICSEND')],
    [
      'Lyrics3 v2',
      ascii(`LYRICSBEGIN${lyrics}${String(lyrics.length + 11).padStart(6, '0')}LYRICS200`),
    ],
    ['APE', ape('Dodoma2026')],
    [
      'all of them',
      all(
        id3('Dodoma2026', true),
        ape('Dodoma2026'),
        ascii('LYRICSBEGINDodoma2026LYRICSEND'),
        ascii('TAGDodoma2026'.padEnd(128, ' ')),
      ),
    ],
  ];

  it.each(TAGS)('keeps only the sound of an MP3: %s', (_, tag) => {
    const sound = [frame(1), frame(2, 1), frame(3)];
    expect(clean(all(id3('Dodoma'), ...sound, tag))).toEqual({ type: 'mp3', bytes: all(...sound) });
    // Between two parts of the sound too.
    expect(clean(all(frame(1), tag, frame(2))).bytes).toEqual(all(frame(1), frame(2)));
  });

  it.each(TAGS)('does not keep %s inside a last frame that was cut short', (_, tag) => {
    for (let left = 5; left < 417; left += 1) {
      let bytes: Uint8Array = new Uint8Array();
      try {
        ({ bytes } = clean(all(frame(1), frame(2), frame(3).slice(0, left), tag)));
      } catch (error) {
        expect(error).toBeInstanceOf(CannotClean);
      }
      expect(holds(bytes, 'Dodoma'), `${left} bytes left`).toBe(false);
    }
  });

  it('drops a last frame that was cut short, and refuses an MP3 with anything unknown', () => {
    expect(clean(all(frame(1), frame(2).slice(0, 200))).bytes).toEqual(frame(1));
    for (const odd of [
      all(frame(1), ascii('Dodoma 2026')),
      all(frame(1), ascii('Dodoma 2026'), frame(2)),
      all(frame(1).slice(0, 200)),
      new Uint8Array([0xff, 0xfb, 0x00, 0, 1, 2, 3]), // A rate that the file does not tell.
    ])
      expect(() => clean(odd)).toThrow(CannotClean);
  });

  it.each([
    ['#!AMR\n', 0x3c, 32],
    ['#!AMR\n', 0x44, 6],
    ['#!AMR-WB\n', 0x44, 61],
    ['#!AMR-WB\n', 0x7c, 1],
  ])('keeps only the sound of an AMR: %j, kind %i', (start, kind, size) => {
    const sound = new Uint8Array([kind, ...Array(size - 1).fill(9)]);
    const good = all(ascii(start), sound, sound);
    expect(clean(good)).toEqual({ type: 'amr', bytes: good });
    if (size > 1) expect(clean(all(good, sound.slice(0, size - 1))).bytes).toEqual(good);
    expect(() => clean(all(good, ascii('GPS -6.17 Dodoma')))).toThrow(CannotClean);
    expect(() => clean(ascii(start))).toThrow(CannotClean);
  });

  it('refuses an AMR in a form that it does not know', () => {
    expect(() => clean(ascii('#!AMR_MC1.0\n\0\0\0\x01'))).toThrow(CannotClean);
  });

  it('takes the notes out of a WAV', () => {
    const chunk = (name: string, body: string) => {
      const size = Buffer.alloc(4);
      size.writeUInt32LE(body.length);
      return Buffer.concat([ascii(name), size, ascii(body), ascii(body.length % 2 ? '\0' : '')]);
    };
    const inside = [
      chunk('fmt ', '0123456789abcdef'),
      chunk('LIST', 'INFO 2026'),
      chunk('data', 'abc'),
    ];
    const wave = chunk('RIFF', Buffer.concat([ascii('WAVE'), ...inside]).toString('latin1'));
    const wav = clean(new Uint8Array(wave));
    expect(wav.type).toBe('wav');
    expect(holds(wav.bytes, '2026')).toBe(false);
    // 12 at the start, 8 + 16 for the format, 8 + 3 + 1 for the sound.
    expect(wav.bytes.length).toBe(48);
    expect(Buffer.from(wav.bytes).readUInt32LE(4)).toBe(40);
  });
});
