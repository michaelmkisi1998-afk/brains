// @vitest-environment jsdom
/**
 * The whole app with every screen, drawn by react-native-web, on the test phone and the test base.
 * What only a real phone has (camera, sound, place) is played here, and is tested on an emulator.
 */
import { DatabaseSync } from 'node:sqlite';
import { act, cleanup, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import type { ReactNode } from 'react';
import { AccessibilityInfo, Alert, Appearance, AppState, BackHandler } from 'react-native';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { respondentWords } from '../../../web/words/respondent';
import { App } from '../app';
import { Base } from '../keep/base-for-tests';
import { Handset, Program } from '../keep/phone-for-tests';
import type { Phone } from '../keep/ports';
import { Store } from '../keep/store';
import { once } from '../once';
import { phoneWords } from '../words';
import { Question } from './question';

const on = vi.hoisted(() => ({ phone: {} as Phone, photos: 0 }));
vi.mock('../phone/android', () => ({
  android: new Proxy({}, { get: (_, name) => on.phone[name as keyof Phone] }),
  takePlain: async (_: string, use: (bytes: Uint8Array) => Promise<void>) =>
    use(new Uint8Array([0xff, 0xd8, 0xff, 0xdb, 0, 4, 1, ++on.photos, 0xff, 0xd9])),
}));
vi.mock('expo-screen-capture', () => ({ usePreventScreenCapture: () => undefined }));
vi.mock('react-native-safe-area-context', () => ({
  SafeAreaProvider: ({ children }: { children: ReactNode }) => children,
  useSafeAreaInsets: () => ({ top: 0, bottom: 0, left: 0, right: 0 }),
}));
vi.mock('./capture', async () => {
  const { PlainButton } = await import('./plain');
  type Taking = { p: { take: string }; done: (uri: string) => void };
  return {
    CaptureFailed: class extends Error {},
    takePlace: async () => ({ lat: -6.17, lon: 35.74, within: 8 }),
    pickFile: async () => new Uint8Array([37, 80, 68, 70]), // A PDF, which cannot be cleaned.
    TakePhoto: ({ p, done }: Taking) => (
      <PlainButton onPress={() => done('photo.jpg')}>{p.take}</PlainButton>
    ),
    TakeSound: () => null,
  };
});

let handset: Handset;
let base: Base;
let program: Program;
let user: ReturnType<typeof userEvent.setup>;
/** What listens to the phone's own back button, the newest last. */
let back: ((event: never) => unknown)[];
const focused = vi.fn();
beforeEach(() => {
  handset = new Handset();
  base = new Base();
  user = userEvent.setup();
  vi.spyOn(AppState, 'addEventListener').mockReturnValue({ remove: () => undefined });
  back = [];
  vi.spyOn(BackHandler, 'addEventListener').mockImplementation((_, heard) => {
    back.push(heard);
    return { remove: () => void back.splice(back.indexOf(heard), 1) };
  });
  Object.assign(AccessibilityInfo, { sendAccessibilityEvent: focused });
  open();
});
afterEach(() => {
  vi.restoreAllMocks();
  cleanup();
  program.close();
  handset.throwAway();
});
function open() {
  cleanup();
  program?.close();
  program = new Program(handset, base);
  on.phone = program.phone;
  once.ready = undefined; // A new program knows nothing of the last one.
  render(<App />);
}
const tap = async (name: RegExp | string) =>
  user.click(await screen.findByRole('button', { name }));
const sees = (text: RegExp | string) => screen.findByText(text);
async function joined() {
  await tap(/^Understood/);
  await user.type(await screen.findByLabelText('Code'), 'abcde-23456');
  await tap(/^Report/);
  await screen.findByRole('button', { name: /Start a new record of House/ });
  await screen.findByRole('button', { name: /^Sync/ });
}

it('warns first, joins, and collects without a connection', async () => {
  await sees(/those records are gone/);
  await joined();
  await sees('0 of 30 done from this phone');
  base.ask = () => Promise.reject(new Error('No network'));
  await tap(/Start a new record/);

  await sees('May I ask you?');
  await tap('Kiswahili');
  await sees('Naomba kukuuliza?');
  await tap('Nakubali');
  await tap('Endelea');
  expect((await screen.findByRole('alert')).textContent).toBe('Tafadhali jibu swali hili.');
  await user.type(screen.getByLabelText('Kijiji gani?'), 'Bahi');
  await waitFor(async () => expect(await filled()).toContain('Bahi'));

  open(); // Android ended the app in the middle of the question.
  await tap(/^Resume/);
  expect(await screen.findByDisplayValue('Bahi')).toBeTruthy();
  await tap('Endelea');
  await tap('Piga picha');
  await tap('Piga picha');
  await sees('Imeongezwa.');
  expect(focused.mock.lastCall?.[0]).toBe(screen.getByText('Nyumba'));
  await tap('Endelea');
  act(() => void back.at(-1)?.({} as never));
  await sees('Nyumba');
  await tap('Endelea');
  await tap('Ongeza');
  await sees('Idadi: 1');
  await tap('Endelea');
  await sees('Watu: 1');
  await tap('Endelea');
  await tap('Endelea');
  await sees('Hilo lilikuwa swali la mwisho.');
  await tap('Maliza');

  await screen.findByLabelText('On this phone, Not sent yet: 1');
  await sees('1 record is not safe at base yet');
  await sees('1 of 30 done from this phone');
  await tap(/^Sync/);
  await sees('Comms down');
  expect(handset.files().sealed).toHaveLength(1);
}, 30_000);
const rows = (sql: string) => {
  const db = new DatabaseSync(`${handset.dir}/brains.db`);
  const found = db.prepare(sql).all();
  db.close();
  return found;
};
const filled = async () => String(rows('SELECT filled FROM drafts')[0]?.filled);

it('shows a respondent the same light screen in the dark, and nothing that moves', async () => {
  vi.spyOn(Appearance, 'getColorScheme').mockReturnValue('dark');
  const grounds = () =>
    new Set(
      Array.from(document.querySelectorAll('div')).map(
        (one) => getComputedStyle(one).backgroundColor,
      ),
    );
  open();
  await joined();
  expect(grounds()).toContain('rgb(18, 24, 25)'); // The operator's own screens follow the phone.
  await tap(/Start a new record/);
  await sees('May I ask you?');
  expect(grounds()).not.toContain('rgb(18, 24, 25)');
  expect(grounds()).toContain('rgb(255, 255, 255)');
  const moving = Array.from(document.querySelectorAll('div')).filter((one) => {
    const { animationName } = getComputedStyle(one);
    return animationName && animationName !== 'none';
  });
  expect(moving).toEqual([]);
});

it('ends a refusal politely, and sends it without answers', async () => {
  await joined();
  await tap(/Start a new record/);
  await tap('Does not agree');
  await sees('Thank you for your time.');
  await tap('Finish');
  await screen.findByLabelText('On this phone, Not sent yet: 1');
  await tap(/^Sync/);
  await screen.findByLabelText('Safe at base, Sent and saved: 1');
  await sees('All records safe at base');
  const [[sent] = []] = [...base.records.values()];
  expect(JSON.parse(sent?.text ?? '')).toMatchObject({ consent: false, answers: {} });
});

it('shows a refused record, and deletes it only after the warning', async () => {
  await joined();
  await tap(/Start a new record/);
  await tap('Does not agree');
  await tap('Finish');
  base.instead.set('/records', ({ records }) => ({
    body: {
      results: (records as object[]).map((one) => ({
        ...one,
        ...{ status: 'refused', reason: 'unknown_form', complete: false, media: [] },
      })),
    },
  }));
  await screen.findByLabelText('On this phone, Not sent yet: 1');
  await tap(/^Sync/);
  await tap(/^Look/);
  await sees(/does not know this form for you/);
  const alert = vi.spyOn(Alert, 'alert').mockImplementation(() => undefined);
  await tap(/^Destroy/);
  const [title, , buttons] = alert.mock.lastCall ?? [];
  expect(title).toBe('Delete this record forever?');
  expect(buttons?.map((one) => one.style)).toEqual(['cancel', 'destructive']);
  await sees(/does not know this form for you/);
  buttons?.[1]?.onPress?.();
  await sees('All clear');
});

it('says when the account is locked, and lets nobody begin', async () => {
  await joined();
  base.instead.set('/me', () => ({ status: 403, body: { type: 'banned', title: 'Banned' } }));
  await tap(/^Sync/);
  await sees('Access locked');
  await sees('Closed. No new records.');
  expect(screen.queryByRole('button', { name: /Start a new record/ })).toBeNull();
});

it('stops the operator before a form is too full', async () => {
  const limits = { ...(base.me.limits as object), group_rows: 1 };
  base.me = { ...base.me, limits };
  await joined();
  await tap(/Start a new record/);
  await tap('Agree');
  await user.type(await screen.findByLabelText('Which village?'), 'Bahi');
  await tap('Next');
  await tap('Next');
  await tap('Add one');
  await sees('1 added');
  await tap('Add one');
  await sees('No more can be added here.');
  await sees('1 added');
});

it('stops with plain words when the key is gone, and asks for nothing', async () => {
  await joined();
  handset.safe.delete('key.database');
  base.asked.length = 0;
  open();
  await sees('The key is gone');
  expect(screen.queryAllByRole('button')).toEqual([]);
  expect(base.asked).toEqual([]);
});

/** Holds the save of a photo, before or after the phone has done it. */
function hold(when: 'before' | 'after') {
  let go = () => {};
  const held = new Promise<void>((done) => {
    go = done;
  });
  const real = Store.prototype.saveDraft;
  let reached = false;
  vi.spyOn(Store.prototype, 'saveDraft').mockImplementation(async function (this: Store, ...about) {
    if (!about[3]) return real.apply(this, about);
    const gone = when === 'after' ? await real.apply(this, about) : undefined;
    reached = true;
    await held;
    return gone ?? real.apply(this, about);
  });
  return { go, reached: () => waitFor(() => expect(reached).toBe(true)) };
}
async function toThePhoto() {
  await joined();
  await tap(/Start a new record/);
  await tap('Agree');
  await user.type(await screen.findByLabelText('Which village?'), 'Bahi');
  await tap('Next');
  await tap('Take a photo');
  await tap('Take the photo');
  await sees('Added.');
}

it('takes no other answer while a photo is being saved', async () => {
  await toThePhoto();
  const save = hold('after');
  await tap('Take a photo');
  await tap('Take the photo');
  await save.reached();
  await tap('Take back my answer');
  await tap('Take a photo');
  expect(screen.queryByRole('button', { name: 'Take the photo' })).toBeNull();
  save.go();
  await waitFor(() => expect(screen.queryByText('One moment.')).toBeNull());
  await sees('Added.');
  const [file, ...more] = rows('SELECT sha256 FROM files');
  expect(more).toEqual([]);
  expect(await filled()).toContain(String(file?.sha256));
  expect(handset.files().sealed).toHaveLength(1);
});

it('goes back to the question whose photo is gone, and does not finish', async () => {
  await toThePhoto();
  await tap('Next');
  await tap('Next');
  rows('DELETE FROM files');
  await tap('Finish');
  await sees('The house');
  await sees(/is no longer on this phone/);
  expect(rows('SELECT 1 FROM records')).toEqual([]);
  await tap('Take back my answer');
  await tap('Next');
  await tap('Next');
  await tap('Finish');
  await screen.findByLabelText('On this phone, Not sent yet: 1');
});

it('opens the phone only once while the screen is made again', async () => {
  await toThePhoto();
  const save = hold('before');
  await tap('Take a photo');
  await tap('Take the photo');
  await save.reached();
  cleanup();
  render(<App />); // Android made the screen again. The program never stopped.
  await screen.findByRole('button', { name: /^Resume/ });
  expect(handset.files().sealed).toHaveLength(2);
  save.go();
  await waitFor(() => expect(handset.files().sealed).toHaveLength(1));
  const [file] = rows('SELECT name FROM files');
  expect(handset.files().sealed).toEqual([file?.name]);
});

it('can be opened again after it could not be', async () => {
  cleanup();
  once.ready = undefined;
  const { safe } = on.phone;
  on.phone = { ...on.phone, safe: { ...safe, get: () => Promise.reject(new Error('Keystore')) } };
  render(<App />);
  await sees('The key cannot be read');
  cleanup();
  on.phone = { ...on.phone, safe };
  render(<App />);
  await sees('Mission brief');
});

it('asks the keyboard to learn nothing from an answer', () => {
  cleanup();
  for (const type of ['short_text', 'long_text', 'integer', 'decimal', 'date', 'time'] as const) {
    render(
      <Question
        step={{ path: 'q', question: { key: 'q', type, label: { en: 'Q' } } as never }}
        {...{ w: respondentWords('en'), p: phoneWords('en'), language: 'en', faults: [] }}
        {...{ value: undefined, put: () => {}, capture: () => {} }}
      />,
    );
    const fields = screen.getAllByRole('textbox');
    for (const field of fields)
      expect(
        ['autocorrect', 'spellcheck', 'autocomplete'].map((name) => field.getAttribute(name)),
        type,
      ).toEqual(['off', 'false', 'off']);
    cleanup();
  }
});
