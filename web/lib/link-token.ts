'use client';

import { useEffect, useState } from 'react';

/** The secret after "#" in an email link. Undefined until the page has read it. */
export function useLinkToken() {
  const [token, setToken] = useState<string>();
  useEffect(() => {
    const read = () => {
      const found = window.location.hash.slice(1);
      setToken((old) => (found.length >= 20 ? found : (old ?? '')));
      // Take it out of the address bar, so it is not left in a shared computer's history.
      if (found.length >= 20) window.history.replaceState(null, '', window.location.pathname);
    };
    read();
    // The page may already be open when the link is followed.
    window.addEventListener('hashchange', read);
    return () => window.removeEventListener('hashchange', read);
  }, []);
  return token;
}
