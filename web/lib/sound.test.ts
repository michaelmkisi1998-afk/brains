import { afterEach, beforeEach, expect, test, vi } from 'vitest';

let started: number;
class Audio {
  state = 'running';
  currentTime = 0;
  sampleRate = 100;
  destination = {};
  node = () => {
    const value = {
      setValueAtTime() {},
      exponentialRampToValueAtTime() {},
      value: 0,
    };
    const made = { gain: value, frequency: value, connect: (to: unknown) => to, stop() {} };
    return { ...made, start: () => started++ };
  };
  createGain = this.node;
  createOscillator = this.node;
  createBufferSource = this.node;
  createBiquadFilter = this.node;
  createBuffer = () => ({ getChannelData: () => new Float32Array(50) });
}

let sound: typeof import('./sound');
let stop: () => void;
beforeEach(async () => {
  started = 0;
  localStorage.clear();
  vi.resetModules();
  vi.stubGlobal('AudioContext', Audio);
  vi.stubGlobal('matchMedia', () => ({ matches: false }));
  sound = await import('./sound');
  stop = sound.listen(document);
});
afterEach(() => {
  stop();
  vi.unstubAllGlobals();
});

const put = (html: string) => {
  document.body.innerHTML = html;
  return (id: string) => document.getElementById(id) as HTMLElement;
};

test('each thing that can be pressed has its own sound, and text has none', () => {
  const at = put(`<p id="text">Words</p><button id="plain"><span id="in">Go</span></button>
    <button id="main" data-sound="heavy"></button><button id="off" disabled></button>
    <button id="busy" aria-disabled="true"></button>
    <div data-sound="none"><button id="quiet"></button></div>
    <button id="odd" data-sound="toString"></button><input id="name">`);
  expect(sound.soundOf(at('in'))).toBe('click');
  expect(sound.soundOf(at('main'))).toBe('heavy');
  for (const id of ['text', 'off', 'busy', 'quiet', 'odd', 'name']) {
    expect(sound.soundOf(at(id)), id).toBeUndefined();
  }
});

test('a click sounds, and one switch stops every sound and is remembered', () => {
  const at = put('<button id="go"></button>');
  at('go').click();
  expect(started).toBe(2);
  sound.changeSound({ on: false });
  at('go').click();
  sound.play('error');
  expect(started).toBe(2);
  expect(sound.readSetting(localStorage.getItem('brains-sound'))).toEqual({
    on: false,
    volume: 0.6,
  });
});

test('nothing sounds before the first click, and ticks never pile up', () => {
  const at = put(
    '<nav><a id="a" href="#a"></a><a id="b" href="#b"></a><a id="c" href="#c"></a></nav>',
  );
  const over = (id: string, time: number) => {
    const event = new MouseEvent('pointerover', { bubbles: true });
    Object.defineProperties(event, {
      pointerType: { value: 'mouse' },
      timeStamp: { value: time },
    });
    at(id).dispatchEvent(event);
  };
  over('a', 0);
  expect(started).toBe(0);
  at('a').click();
  started = 0;
  over('b', 1000);
  over('c', 1030);
  over('a', 1059);
  expect(started).toBe(1);
  over('b', 1060);
  expect(started).toBe(2);
});

test('a broken setting is replaced by the usual one', () => {
  for (const text of [null, 'x', 'null', '{"volume":7}', '{"volume":"loud"}']) {
    expect(sound.readSetting(text)).toEqual({ on: true, volume: 0.6 });
  }
  expect(sound.readSetting('{"on":true,"volume":0}').volume).toBe(0);
});
