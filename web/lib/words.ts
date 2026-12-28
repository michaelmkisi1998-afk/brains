import { en } from '@/words/en';

/** English only, until a Swahili speaker has checked the translation. */
export const words = en;

const date = new Intl.DateTimeFormat('en-GB', { dateStyle: 'medium' });
const moment = new Intl.DateTimeFormat('en-GB', { dateStyle: 'medium', timeStyle: 'short' });
export const showDate = (iso: string) => date.format(new Date(iso));
export const showTime = (iso: string) => moment.format(new Date(iso));
const clock = new Intl.DateTimeFormat('en-GB', { hour: '2-digit', minute: '2-digit' });
export const showClock = (iso: string) => clock.format(new Date(iso));
