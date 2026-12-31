import { expect, it } from 'vitest';
import { mayAskFrom } from './address';

it('asks only over HTTPS, except a local address in a test build', () => {
  const [live, test] = [mayAskFrom(false), mayAskFrom(true)];
  for (const url of ['https://brains.example', 'https://brains.example:8443/api?x=1'])
    expect([live(url), test(url)]).toEqual([true, true]);
  for (const url of ['http://10.0.2.2:8021/api', 'http://127.0.0.1:57070/a', 'http://localhost'])
    expect([live(url), test(url)]).toEqual([false, true]);
  for (const url of [
    ...['', 'brains.example', 'http://brains.example', 'ftp://127.0.0.1/a'],
    ...['http://127.0.0.1.brains.example/', 'http://127.0.0.1@brains.example/', '//127.0.0.1'],
  ])
    expect([live(url), test(url)]).toEqual([false, false]);
});
