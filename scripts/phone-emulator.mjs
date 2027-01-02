// The built phone app on a running Android emulator: join, collect with no network, end the app in
// the middle, look for anything that can be read from outside, and sync. Everything goes through
// adb, as a person would tap. The image must allow "adb root", or the check from outside proves
// nothing.
import { existsSync, mkdtempSync, readdirSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import sharp from 'sharp';
import { root, run } from './run.mjs';

const APP = 'space.brains.field.test';
const APK = join(root, 'mobile/android/app/build/outputs/apk/release/app-release.apk');
const ADB = join(process.env.ANDROID_HOME ?? '', 'platform-tools', 'adb');
const HOME = `/data/data/${APP}`;
const wait = (ms) => new Promise((go) => setTimeout(go, ms));

async function adb(...args) {
  const { code, output } = await run('adb', ADB, args);
  if (code !== 0) throw new Error(`adb ${args.join(' ')}\n${output}`);
  return output;
}
const shell = (...args) => adb('shell', ...args);
/** One that fails does not hide the others, because every run takes a quarter of an hour. */
const wrong = [];
const check = (right, name, why = '') => {
  if (!right) wrong.push(name);
  console.log(right ? `pass  ${name}` : `FAIL  ${name}  ${why}`);
};

/** What is on the screen, with the middle of each part. */
async function parts() {
  const xml = await adb('exec-out', 'uiautomator', 'dump', '/dev/tty').catch(() => '');
  const plain = (text) =>
    text
      .replace(/&#(\d+);/g, (_, n) => String.fromCodePoint(n))
      .replace(/&quot;/g, '"')
      .replace(/&lt;/g, '<')
      .replace(/&gt;/g, '>')
      .replace(/&apos;/g, "'")
      .replace(/&amp;/g, '&');
  return [...xml.matchAll(/<node [^>]*>/g)].map(([node]) => {
    const get = (name) => plain(new RegExp(` ${name}="([^"]*)"`).exec(node)?.[1] ?? '');
    const [left, top, right, bottom] = (get('bounds').match(/\d+/g) ?? []).map(Number);
    return {
      ...{ text: get('text'), says: get('content-desc'), field: get('class').endsWith('EditText') },
      ...{ x: Math.round((left + right) / 2), y: Math.round((top + bottom) / 2) },
      flat: bottom - top < 8,
    };
  });
}

/** Waits for it, and looks further down the page now and then. */
async function find(what, name, seconds = 60) {
  const end = Date.now() + seconds * 1000;
  for (let n = 1; Date.now() < end; n++) {
    const found = (await parts()).find((one) => !one.flat && what(one));
    if (found) return found;
    // Down for three turns, then up again.
    if (n % 2 === 0) await shell('input', 'swipe', ...(n % 12 < 7 ? DOWN : UP));
    await wait(500);
  }
  const seen = (await parts()).map((one) => one.text || one.says).filter(Boolean);
  throw new Error(`"${name}" did not come. On the screen: ${JSON.stringify(seen)}`);
}
const DOWN = ['400', '1100', '400', '600', '300'];
const UP = ['400', '600', '400', '1100', '300'];
const sees = (words, seconds) =>
  find((one) => words.test(one.text) || words.test(one.says), String(words), seconds);
const tapAt = ({ x, y }) => shell('input', 'tap', String(x), String(y));
const tap = async (words) => tapAt(await sees(words));
async function type(text) {
  await tapAt(await find((one) => one.field, 'a field'));
  await wait(500);
  await shell('input', 'text', text);
}
const open = () => shell('monkey', '-p', APP, '-c', 'android.intent.category.LAUNCHER', '1');
const end = () => shell('am', 'force-stop', APP);
const planes = (way) => shell('cmd', 'connectivity', 'airplane-mode', way);

/** Everything that the app has on the phone, copied out by an administrator. */
async function everyFile() {
  const folder = mkdtempSync(join(tmpdir(), 'brains-pulled-'));
  await adb('root');
  await adb('wait-for-device');
  await adb('pull', HOME, folder);
  await adb('unroot');
  await adb('wait-for-device');
  const files = readdirSync(folder, { recursive: true, withFileTypes: true })
    .filter((one) => one.isFile())
    .map((one) => ({ path: join(one.parentPath, one.name).replaceAll('\\', '/') }))
    .map(({ path }) => ({ path, bytes: readFileSync(path) }));
  rmSync(folder, { recursive: true, force: true });
  return files;
}
const isSealed = ({ path }) => path.includes('/files/sealed/');

export async function runOnEmulator({ code }) {
  if (!existsSync(APK)) throw new Error('Build the app first. See .github/workflows/check.yml');
  await adb('logcat', '-c');
  await adb('install', '-r', APK);
  await shell('pm', 'grant', APP, 'android.permission.CAMERA');

  await open();
  await tap(/^Understood, /);
  await type(code);
  await tap(/^Report, /);
  await sees(/^Start, /);
  console.log('pass  joined, and the form is here');

  await planes('enable');
  await tap(/^Start, /);
  await tap(/^Agree$/);
  await type('Bahi');
  await find((one) => one.field && one.text === 'Bahi', 'Bahi in the field');
  await wait(1000);
  await end();
  await open();
  await tap(/^Resume, /);
  await find((one) => one.field && one.text === 'Bahi', 'Bahi, after the app was ended');
  console.log('pass  the answer is still there after the app was ended');
  await tap(/^Next$/);
  await tap(/^Take a photo$/);
  await sees(/^Take the photo$/);
  await wait(3000); // The camera starts.
  await tap(/^Take the photo$/);
  await tap(/^Use this photo$/);
  await sees(/^Added\.$/);
  await tap(/^Next$/);
  await sees(/^People$/);
  await tap(/^Next$/);
  await tap(/^Finish$/);
  await sees(/^On this phone, Not sent yet: 1$/);
  await tap(/^Start, /);
  await tap(/^Does not agree$/);
  await tap(/^Finish$/);
  await sees(/^On this phone, Not sent yet: 2$/);
  await tap(/^Sync, /);
  await sees(/^Comms down$/);
  await end();

  await open();
  await sees(/^On this phone, Not sent yet: 2$/);
  console.log('pass  both records are still there after a sync with no network and an end');
  await lookFromOutside(code);

  await planes('disable');
  await wait(5000);
  await tap(/^Sync, /);
  // The base checks the photo for viruses, and the app asks again by itself.
  await sees(/^Safe at base, Sent and saved: 2$/, 600);
  const left = (await everyFile()).filter(isSealed);
  check(left.length === 0, 'the photo left the phone once it was at base');

  await end();
  await adb('root');
  await adb('wait-for-device');
  await shell('rm', '-f', `${HOME}/shared_prefs/SecureStore.xml`);
  await adb('unroot');
  await adb('wait-for-device');
  await open();
  await sees(/^The key is gone$/);
  const kept = (await everyFile()).some(({ path }) => path.endsWith('/brains.db'));
  check(kept, 'without its key, the database is neither opened nor replaced');
  if (wrong.length) throw new Error(`${wrong.length} checks failed: ${wrong.join('; ')}`);
}

async function lookFromOutside(code) {
  const shot = await run('picture', ADB, ['exec-out', 'uiautomator', 'dump', '/dev/tty']);
  check(shot.output.includes(APP), 'the app is in front');
  await shell('screencap', '-p', '/data/local/tmp/seen.png');
  const picture = join(tmpdir(), 'brains-seen.png');
  await adb('pull', '/data/local/tmp/seen.png', picture);
  const { channels } = await sharp(picture).stats();
  // Only the clock and the three buttons of Android may shine through.
  check(
    channels.slice(0, 3).every((one) => one.mean < 8),
    'a screenshot of the app is black',
    channels.map((one) => one.mean.toFixed(1)).join(' '),
  );

  const flags = await shell('dumpsys', 'package', APP);
  check(!/\bALLOW_BACKUP\b/.test(flags), 'Android makes no backup of the app');
  check(!/\bDEBUGGABLE\b/.test(flags), 'the app is a release build');
  const refused = await run('outside', ADB, ['shell', 'ls', `${HOME}/files`]);
  check(/denied/i.test(refused.output), 'nobody but the app opens its folder');

  const files = await everyFile();
  const database = files.filter(({ path }) => /brains\.db(-wal)?$/.test(path));
  check(
    database.some(({ bytes }) => bytes.length > 0),
    'the database is there',
  );
  check(
    database.every(
      ({ bytes }) => !bytes.includes('SQLite format 3') && !bytes.includes('CREATE TABLE'),
    ),
    'the database file is encrypted',
  );
  check(files.filter(isSealed).length === 1, 'the photo is there, sealed');
  const JPEG = Buffer.from([0xff, 0xd8, 0xff]);
  const photos = files.filter(({ bytes }) => bytes.subarray(0, 3).equals(JPEG));
  check(photos.length === 0, 'no plain photo is left anywhere');
  const spoken = files.filter(({ bytes }) => bytes.includes('Bahi') || bytes.includes('"village"'));
  const where = (found) => found.map(({ path }) => path.split(APP).pop()).join(' ');
  check(spoken.length === 0, 'no answer can be read in any file of the app', where(spoken));
  const log = await adb('logcat', '-d');
  check(!log.includes('Bahi') && !log.includes(code), 'no answer and no code is in the log');
}
