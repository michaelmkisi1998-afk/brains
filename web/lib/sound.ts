import { useSyncExternalStore } from 'react';

/** Every sound is worked out here when it plays, so there is no file to load and none to license. */

type Tone = {
  /** A tone in hertz that may slide to another one, or a burst of noise through a filter. */
  from: number;
  to?: number;
  noise?: boolean;
  at?: number;
  ms: number;
  loud: number;
};

const SOUNDS = {
  tick: [{ noise: true, from: 5200, ms: 30, loud: 0.1 }],
  click: [
    { noise: true, from: 3400, ms: 35, loud: 0.45 },
    { from: 1900, to: 900, ms: 80, loud: 0.14 },
  ],
  heavy: [
    { noise: true, from: 2300, ms: 60, loud: 0.5 },
    { from: 150, to: 52, ms: 150, loud: 0.6 },
  ],
  gate: [
    { noise: true, from: 1500, ms: 170, loud: 0.3 },
    { noise: true, from: 2800, at: 170, ms: 50, loud: 0.55 },
    { from: 95, to: 42, at: 290, ms: 210, loud: 0.7 },
    { noise: true, from: 800, at: 290, ms: 130, loud: 0.45 },
  ],
  back: [
    { noise: true, from: 1300, ms: 40, loud: 0.3 },
    { from: 520, to: 260, ms: 80, loud: 0.16 },
  ],
  good: [
    { from: 660, ms: 130, loud: 0.2 },
    { from: 990, at: 140, ms: 160, loud: 0.2 },
  ],
  comms: [
    { noise: true, from: 2600, ms: 50, loud: 0.2 },
    { from: 1250, at: 50, ms: 80, loud: 0.14 },
    { from: 1250, at: 170, ms: 80, loud: 0.14 },
  ],
  error: [
    { from: 230, ms: 130, loud: 0.26 },
    { from: 175, at: 150, ms: 150, loud: 0.26 },
  ],
} satisfies Record<string, Tone[]>;
export type Sound = keyof typeof SOUNDS;

type Setting = { on: boolean; volume: number };
const START: Setting = { on: true, volume: 0.6 };
const PLACE = 'brains-sound';
const watching = new Set<() => void>();
let setting: Setting | undefined;

export function readSetting(text: string | null): Setting {
  try {
    const kept = JSON.parse(text ?? '') as Partial<Setting> | null;
    const volume = Number(kept?.volume);
    return {
      on: kept?.on !== false,
      volume: volume >= 0 && volume <= 1 ? volume : START.volume,
    };
  } catch {
    return START;
  }
}

function now(): Setting {
  if (!setting) {
    try {
      setting = readSetting(localStorage.getItem(PLACE));
    } catch {
      setting = START; // The browser keeps nothing. The choice then lasts for this visit.
    }
  }
  return setting;
}

export function changeSound(change: Partial<Setting>) {
  setting = { ...now(), ...change };
  try {
    localStorage.setItem(PLACE, JSON.stringify(setting));
  } catch {
    // As above.
  }
  for (const tell of watching) tell();
}

function watch(tell: () => void) {
  const otherTab = (event: StorageEvent) => {
    if (event.key !== PLACE) return;
    setting = undefined;
    tell();
  };
  watching.add(tell);
  window.addEventListener('storage', otherTab);
  return () => {
    watching.delete(tell);
    window.removeEventListener('storage', otherTab);
  };
}

export const useSound = () => useSyncExternalStore(watch, now, () => START);

let machine: AudioContext | undefined;
let hiss: AudioBuffer | undefined;

/** Browsers allow sound only after a click or a key, so nothing is prepared before one. */
export function wake() {
  if (!now().on || typeof AudioContext === 'undefined') return;
  machine ??= new AudioContext();
  if (machine.state === 'suspended') machine.resume().catch(() => {});
}

export function play(name: Sound) {
  const { on, volume } = now();
  if (!on || !volume || !machine) return;
  const start = machine.currentTime + 0.005;
  for (const tone of SOUNDS[name] as Tone[]) make(machine, tone, start, volume);
}

function make(audio: AudioContext, tone: Tone, start: number, volume: number) {
  const from = start + (tone.at ?? 0) / 1000;
  const end = from + tone.ms / 1000;
  const gain = audio.createGain();
  gain.gain.setValueAtTime(0.0001, from);
  gain.gain.exponentialRampToValueAtTime(tone.loud * volume, from + 0.003);
  gain.gain.exponentialRampToValueAtTime(0.0001, end);
  gain.connect(audio.destination);
  if (tone.noise) {
    const source = audio.createBufferSource();
    source.buffer = hiss ??= noise(audio);
    const filter = audio.createBiquadFilter();
    filter.type = 'bandpass';
    filter.frequency.value = tone.from;
    source.connect(filter).connect(gain);
    source.start(from);
    source.stop(end);
  } else {
    const source = audio.createOscillator();
    source.type = 'triangle';
    source.frequency.setValueAtTime(tone.from, from);
    if (tone.to) source.frequency.exponentialRampToValueAtTime(tone.to, end);
    source.connect(gain);
    source.start(from);
    source.stop(end);
  }
}

function noise(audio: AudioContext) {
  const buffer = audio.createBuffer(1, audio.sampleRate / 2, audio.sampleRate);
  const data = buffer.getChannelData(0);
  for (let i = 0; i < data.length; i++) data[i] = Math.random() * 2 - 1;
  return buffer;
}

const PRESSED =
  'button, a[href], summary, [role=tab], input[type=checkbox], input[type=radio], input[type=submit]';

/** What a click here sounds like. A part of the page marked data-sound="none" is silent. */
export function soundOf(target: EventTarget | null): Sound | undefined {
  const pressed = target instanceof Element ? target.closest(PRESSED) : null;
  if (!pressed || pressed.matches(':disabled, [aria-disabled=true]')) return undefined;
  const name = pressed.closest<HTMLElement>('[data-sound]')?.dataset.sound ?? 'click';
  return Object.hasOwn(SOUNDS, name) ? (name as Sound) : undefined;
}

const GAP = 60;

/** Listens to the whole page. Gives back how to stop. */
export function listen(page: Document): () => void {
  let last: Element | null = null;
  let ticked = Number.NEGATIVE_INFINITY;
  const click = (event: Event) => {
    const name = soundOf(event.target);
    if (!name) return;
    wake();
    play(name);
    if (now().on && matchMedia('(pointer: coarse)').matches) navigator.vibrate?.(8);
  };
  const over = (event: PointerEvent) => {
    const target = event.target instanceof Element ? event.target : null;
    const item = target?.closest('nav a, nav button, [role=tab]') ?? null;
    if (item === last) return;
    last = item;
    if (!item || event.pointerType !== 'mouse' || event.timeStamp - ticked < GAP) return;
    ticked = event.timeStamp;
    play('tick');
  };
  page.addEventListener('click', click, true);
  page.addEventListener('pointerover', over);
  return () => {
    page.removeEventListener('click', click, true);
    page.removeEventListener('pointerover', over);
  };
}
