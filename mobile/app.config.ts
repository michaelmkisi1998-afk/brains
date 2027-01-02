import { mkdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import type { ExpoConfig } from 'expo/config';
import {
  AndroidConfig,
  type ConfigPlugin,
  withAndroidManifest,
  withDangerousMod,
} from 'expo/config-plugins';
import app from './package.json';
import { mayAskFrom } from './src/keep/address.ts';

/**
 * Two settings, read when the app is built:
 *   EXPO_PUBLIC_BRAINS_ADDRESS  where BRAINS is, such as https://brains.example
 *   EXPO_PUBLIC_BRAINS_TEST     1 for a test build, which may also ask a local address without HTTPS
 */
const address = process.env.EXPO_PUBLIC_BRAINS_ADDRESS ?? '';
const test = process.env.EXPO_PUBLIC_BRAINS_TEST === '1';
if (address.endsWith('/') || (address && !mayAskFrom(test)(address)))
  throw new Error('EXPO_PUBLIC_BRAINS_ADDRESS must start with https:// and have no / at the end');

/** What makes the Android project, and what Gradle runs to put the code into the app. */
const MAKES = ['prebuild', 'run:android', 'export:embed'];
if (!address && process.argv.some((one) => MAKES.includes(one)))
  throw new Error('Set EXPO_PUBLIC_BRAINS_ADDRESS first. Without it, the app could reach no base');

const AREAS = ['root', 'file', 'database', 'sharedpref', 'external', 'device_root', 'device_file'];
const leaveOut = [...AREAS, 'device_database', 'device_sharedpref']
  .map((area) => `<exclude domain="${area}" path="." />`)
  .join('');

/**
 * Nothing leaves the phone by itself. "allowBackup" stops the copy to a Google account. From
 * Android 12 on, moving to a new phone needs its own rules, and would copy the database without its
 * key.
 */
const withNothingCopied: ConfigPlugin = (config) => {
  const written = withDangerousMod(config, [
    'android',
    (mod) => {
      const folder = join(mod.modRequest.platformProjectRoot, 'app/src/main/res/xml');
      mkdirSync(folder, { recursive: true });
      const rules = `<cloud-backup>${leaveOut}</cloud-backup><device-transfer>${leaveOut}</device-transfer>`;
      writeFileSync(
        join(folder, 'nothing_copied.xml'),
        `<?xml version="1.0" encoding="utf-8"?>\n<data-extraction-rules>${rules}</data-extraction-rules>\n`,
      );
      return mod;
    },
  ]);
  return withAndroidManifest(written, (mod) => {
    const main = AndroidConfig.Manifest.getMainApplicationOrThrow(mod.modResults).$;
    main['android:dataExtractionRules'] = '@xml/nothing_copied';
    main['android:usesCleartextTraffic'] = String(test) as 'true' | 'false';
    return mod;
  });
};

const config: ExpoConfig = {
  name: 'BRAINS',
  slug: 'brains',
  version: app.version,
  platforms: ['android'],
  orientation: 'portrait',
  android: {
    // Its own name, so that a test build never takes the place of the real app and its records.
    package: test ? 'space.brains.field.test' : 'space.brains.field',
    versionCode: 1,
    allowBackup: false,
    blockedPermissions: [
      'android.permission.READ_EXTERNAL_STORAGE',
      'android.permission.WRITE_EXTERNAL_STORAGE',
      'android.permission.SYSTEM_ALERT_WINDOW',
      'android.permission.READ_MEDIA_IMAGES',
    ],
  },
  plugins: [
    ['expo-sqlite', { useSQLCipher: true, enableFTS: false }],
    ['expo-secure-store', { configureAndroidBackup: false }],
    // Without the barcode reader, which is a part from Google that BRAINS does not need.
    ['expo-camera', { barcodeScannerEnabled: false }],
    ['expo-audio', { enableBackgroundPlayback: false }],
    'expo-location',
    withNothingCopied as unknown as string,
  ],
};
export default config;
