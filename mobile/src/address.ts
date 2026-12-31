import app from '../package.json';
import { mayAskFrom } from './keep/address';

/** Written into the app when it is built. See app.config.ts. */
export const ADDRESS = process.env.EXPO_PUBLIC_BRAINS_ADDRESS ?? '';
export const mayAsk = mayAskFrom(process.env.EXPO_PUBLIC_BRAINS_TEST === '1');
export const VERSION = app.version;
