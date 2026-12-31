// @vitest-environment jsdom
import { cleanup, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, expect, it, vi } from 'vitest';
import { phoneWords } from '../words';
import { TakePhoto, TakeSound } from './capture';

const phone = vi.hoisted(() => ({
  deleted: [] as string[],
  take: (_: { uri: string }) => {},
  stop: () => {},
}));
vi.mock('expo-camera', async () => {
  const { useImperativeHandle } = await import('react');
  return {
    useCameraPermissions: () => [{ granted: true }, async () => ({ granted: true })],
    CameraView: ({ ref }: { ref: never }) => {
      useImperativeHandle(ref, () => ({
        takePictureAsync: () =>
          new Promise((done) => {
            phone.take = done;
          }),
      }));
      return null;
    },
  };
});
vi.mock('expo-audio', () => ({
  RecordingPresets: { HIGH_QUALITY: {} },
  requestRecordingPermissionsAsync: async () => ({ granted: true }),
  setAudioModeAsync: async () => undefined,
  useAudioRecorder: () => ({
    ...{ uri: 'sound.m4a', record: () => undefined, prepareToRecordAsync: async () => undefined },
    stop: () =>
      new Promise<void>((done) => {
        phone.stop = done;
      }),
  }),
}));
vi.mock('expo-location', () => ({}));
vi.mock('expo-file-system', () => ({
  File: class {
    exists = true;
    constructor(readonly uri: string) {}
    delete() {
      phone.deleted.push(this.uri);
    }
  },
}));
vi.mock('react-native-safe-area-context', () => ({
  useSafeAreaInsets: () => ({ top: 0, bottom: 0, left: 0, right: 0 }),
}));
afterEach(() => {
  cleanup();
  phone.deleted.length = 0;
});
const told = () => ({ p: phoneWords('en'), done: vi.fn(), fail: vi.fn(), cancel: vi.fn() });
const tap = async (name: string) => userEvent.click(await screen.findByRole('button', { name }));
const soon = () => new Promise((go) => setTimeout(go, 20));

it('deletes a photo that comes after the screen has closed', async () => {
  const to = told();
  render(<TakePhoto {...to} />);
  await tap('Take the photo');
  cleanup();
  phone.take({ uri: 'late.jpg' });
  await soon();
  expect([phone.deleted, to.fail.mock.calls]).toEqual([['late.jpg'], []]);
});

it('deletes a photo that nobody used, and leaves a used one to whoever took it', async () => {
  for (const used of [false, true]) {
    const to = told();
    render(<TakePhoto {...to} />);
    await tap('Take the photo');
    phone.take({ uri: 'here.jpg' });
    await screen.findByRole('button', { name: 'Use this photo' });
    if (used) await tap('Use this photo');
    phone.deleted.length = 0;
    cleanup();
    expect(phone.deleted).toEqual(used ? [] : ['here.jpg']);
    expect(to.done).toHaveBeenCalledTimes(used ? 1 : 0);
  }
});

it('does not keep a sound that ends after the screen has closed', async () => {
  const to = told();
  render(<TakeSound {...to} />);
  await tap('Start recording');
  await tap('Stop and keep it');
  cleanup();
  phone.stop();
  await soon();
  expect([phone.deleted, to.done.mock.calls]).toEqual([['sound.m4a'], []]);
});
