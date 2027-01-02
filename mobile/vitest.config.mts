import { join } from 'node:path';
import { defineConfig } from 'vitest/config';

const shared = join(import.meta.dirname, '../node_modules');

export default defineConfig({
  resolve: {
    alias: [
      // The screens are drawn in a browser stand-in here, with the React that the tools beside it
      // use. Two versions of React do not work together.
      { find: /^react-native$/, replacement: 'react-native-web' },
      { find: /^react(\/.*)?$/, replacement: `${shared}/react$1` },
    ],
  },
  test: {
    // The second one needs a real base, which scripts/phone.mjs starts.
    include: [process.env.BRAINS_PHONE_BASE ? 'src/**/*.real.ts' : 'src/**/*.test.{ts,tsx}'],
    environment: 'node',
    maxWorkers: 2,
  },
});
