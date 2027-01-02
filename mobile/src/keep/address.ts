/** The computer that runs a test, as a phone and as an emulator see it. */
const LOCAL = ['127.0.0.1', 'localhost', '10.0.2.2'];

/** Only HTTPS, except to a local address and only in an app that was built for a test. */
export const mayAskFrom =
  (test: boolean) =>
  (url: string): boolean => {
    const [, how, place] = /^(https?):\/\/([^/?#@:\s]+)(:\d+)?(?=[/?#]|$)/.exec(url) ?? [];
    return how === 'https' || (test && !!place && LOCAL.includes(place));
  };
