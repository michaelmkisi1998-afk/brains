import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import { Refusal } from './api';
import type { Text } from './blocks';
import type { Draft } from './device-store';
import { PAUSE, Saver, type Section } from './saver';

const refusal = (status: number) => new Refusal('x', status, '', '', '');
const say = (text: string): Text => ({
  heading: 'H',
  level: 1,
  blocks: [{ kind: 'paragraph', runs: [{ text }] }] as Text['blocks'],
});

/** The server's own rule: a text is saved only over the version it was made from. */
function server(first = 'one') {
  let version = 1;
  let text = say(first);
  const shown = () => ({ ...text, id: 's', row_version: version, updated_at: `t${version}` });
  const put = (next: Text) => {
    text = structuredClone(next);
    version += 1;
  };
  return {
    down: false,
    status: 0,
    loseAnswer: false,
    writes: 0,
    get text() {
      return text;
    },
    put,
    bump: () => {
      version += 1;
    },
    async read() {
      if (this.down) throw refusal(this.status);
      return shown() as unknown as Section;
    },
    async write(next: Text, over: number) {
      this.writes += 1;
      if (this.down) throw refusal(this.status);
      if (over !== version) throw refusal(412);
      put(next);
      if (this.loseAnswer) {
        this.loseAnswer = false;
        throw refusal(0);
      }
      return shown() as unknown as Section;
    },
  };
}

let site: ReturnType<typeof server>;
let shelf: Partial<Draft> | undefined;
const box = {
  keep: async (draft: Partial<Draft>) => {
    shelf = structuredClone(draft);
  },
  drop: async () => {
    shelf = undefined;
  },
};
const open = async (draft?: Partial<Draft>) =>
  new Saver(
    await site.read(),
    () => site.read(),
    (text, version) => site.write(text, version),
    box,
    draft as Draft | undefined,
  );

beforeEach(() => {
  vi.useFakeTimers();
  site = server();
  shelf = undefined;
});
afterEach(() => vi.useRealTimers());

test('keeps every change on the device at once, and sends it after a pause', async () => {
  const saver = await open();
  saver.change(say('two'));
  await vi.advanceTimersByTimeAsync(1);
  expect(shelf?.text).toEqual(say('two'));
  expect(saver.look.state).toBe('saving');
  expect(site.writes).toBe(0);
  await vi.advanceTimersByTimeAsync(PAUSE);
  expect(site.text).toEqual(say('two'));
  expect(saver.look).toMatchObject({ state: 'saved', savedAt: 't2' });
  expect(shelf).toBeUndefined();
});

test('someone who never pauses is still saved', async () => {
  const saver = await open();
  for (let n = 0; n < 24; n += 1) {
    saver.change(say(`word ${n}`));
    await vi.advanceTimersByTimeAsync(500);
  }
  expect(site.writes).toBeGreaterThan(0);
});

test('what is typed while the last text is on its way is sent too', async () => {
  const saver = await open();
  saver.change(say('two'));
  const sent = saver.flush();
  saver.change(say('three'));
  expect(await sent).toBe(true);
  expect(site.text).toEqual(say('three'));
});

test('says offline, keeps the text, and sends it when the line is back', async () => {
  const saver = await open();
  site.down = true;
  saver.change(say('two'));
  await vi.advanceTimersByTimeAsync(PAUSE);
  expect(saver.look.state).toBe('offline');
  expect(shelf?.text).toEqual(say('two'));
  site.down = false;
  await vi.advanceTimersByTimeAsync(2000);
  expect(saver.look.state).toBe('saved');
  expect(site.text).toEqual(say('two'));
});

test('a refused text is not sent again until it changes', async () => {
  const saver = await open();
  Object.assign(site, { down: true, status: 422 });
  saver.change(say('two'));
  await vi.advanceTimersByTimeAsync(60_000);
  expect(saver.look).toMatchObject({ state: 'failed', problem: { status: 422 } });
  site.down = false;
  expect(site.writes).toBe(1);
  saver.change(say('three'));
  await vi.advanceTimersByTimeAsync(PAUSE);
  expect(site.text).toEqual(say('three'));
});

test('another change is never replaced silently, and either text can win', async () => {
  for (const choice of ['mine', 'theirs'] as const) {
    site = server();
    const saver = await open();
    site.put(say('other tab'));
    saver.change(say('mine'));
    await vi.advanceTimersByTimeAsync(PAUSE);
    expect(site.text).toEqual(say('other tab'));
    expect(saver.look).toMatchObject({ state: 'failed', clash: say('other tab') });
    const { writes } = site;
    saver.change(say('mine, longer'));
    await saver.flush();
    await vi.advanceTimersByTimeAsync(60_000);
    expect(site.writes).toBe(writes);
    expect(site.text).toEqual(say('other tab'));
    expect(shelf?.text).toEqual(say('mine, longer'));
    if (choice === 'mine') await saver.keepMine();
    else saver.takeTheirs();
    await vi.advanceTimersByTimeAsync(1);
    expect(site.text).toEqual(say(choice === 'mine' ? 'mine, longer' : 'other tab'));
    expect(saver.text).toEqual(site.text);
    expect(saver.look.state).toBe('saved');
    expect(shelf).toBeUndefined();
  }
});

test('a third change while the person is choosing is shown as well', async () => {
  const saver = await open();
  site.put(say('second'));
  saver.change(say('mine'));
  await saver.flush();
  site.put(say('third'));
  await saver.keepMine();
  expect(site.text).toEqual(say('third'));
  expect(saver.look.clash).toMatchObject(say('third'));
});

test('a new place in the list is not a clash', async () => {
  const saver = await open();
  site.bump();
  saver.change(say('two'));
  expect(await saver.flush()).toBe(true);
  expect(site.text).toEqual(say('two'));
});

test('an answer that got lost is not a clash, even after more typing', async () => {
  const saver = await open();
  site.loseAnswer = true;
  saver.change(say('two'));
  expect(await saver.flush()).toBe(false);
  saver.change(say('three'));
  expect(await saver.flush()).toBe(true);
  expect(site.text).toEqual(say('three'));
  expect(saver.look.clash).toBeUndefined();
});

test('text left behind by a closed page is sent by the next one', async () => {
  const closed = await open();
  site.down = true;
  closed.change(say('two'));
  await closed.flush();
  closed.stop();
  site.down = false;
  const saver = await open(shelf);
  expect(saver.text).toEqual(say('two'));
  await vi.advanceTimersByTimeAsync(PAUSE);
  expect(site.text).toEqual(say('two'));
  expect(shelf).toBeUndefined();
});

test('text left behind does not replace what was saved since', async () => {
  const saver = await open({ text: say('old'), base: say('zero'), version: 0, tried: [] });
  await vi.advanceTimersByTimeAsync(PAUSE);
  expect(site.text).toEqual(say('one'));
  expect(saver.look.clash).toMatchObject(say('one'));
});

test('text left behind whose answer got lost is not a clash', async () => {
  site.put(say('two'));
  const saver = await open({
    text: say('three'),
    base: say('one'),
    version: 1,
    tried: [say('two')],
  });
  await vi.advanceTimersByTimeAsync(PAUSE);
  expect(site.text).toEqual(say('three'));
  expect(saver.look.clash).toBeUndefined();
});

test('a text that is only looked at follows changes made elsewhere', async () => {
  const saver = await open();
  site.put(say('two'));
  await saver.sync();
  expect(saver.text).toEqual(say('two'));
  expect(saver.look).toMatchObject({ state: 'saved', turn: 1 });
  expect(site.writes).toBe(0);
});

test('typing that starts while it looks is not replaced', async () => {
  const saver = await open();
  site.put(say('two'));
  const looking = saver.sync();
  saver.change(say('mine'));
  await looking;
  expect(saver.text).toEqual(say('mine'));
});

test('a removed section keeps its text here', async () => {
  const saver = await open();
  Object.assign(site, { down: true, status: 404 });
  saver.change(say('two'));
  await saver.flush();
  expect(saver.look.gone).toBe(true);
  expect(shelf?.text).toEqual(say('two'));
});

test('warns before closing only if the device did not keep the text', async () => {
  const saver = await open();
  site.down = true;
  saver.change(say('two'));
  expect(saver.atRisk).toBe(true);
  await saver.flush();
  expect(saver.atRisk).toBe(false);
  box.keep = async () => {
    throw new Error('full');
  };
  saver.change(say('three'));
  await saver.flush();
  expect(saver.atRisk).toBe(true);
  expect(saver.look.kept).toBe(false);
});
