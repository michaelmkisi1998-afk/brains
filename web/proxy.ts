import { type NextRequest, NextResponse } from 'next/server';
import { storeOrigin } from './lib/store-origin';

/** Lets the browser run only our own scripts. Each page gets a new number that they must carry. */
export function proxy(request: NextRequest) {
  const nonce = crypto.randomUUID();
  const dev = process.env.NODE_ENV === 'development';
  const store = storeOrigin() ?? ''; // Files go straight to it, and pictures come from it.
  const policy = [
    "default-src 'self'",
    `script-src 'self' 'nonce-${nonce}' 'strict-dynamic'${dev ? " 'unsafe-eval'" : ''}`,
    "style-src 'self' 'unsafe-inline'",
    `img-src 'self' data: ${store}`.trim(),
    `connect-src 'self' ${store}${dev ? ' ws:' : ''}`.trim(),
    "object-src 'none'",
    "base-uri 'none'",
    "form-action 'self'",
    "frame-ancestors 'none'",
  ].join('; ');
  const headers = new Headers(request.headers);
  headers.set('x-nonce', nonce);
  headers.set('Content-Security-Policy', policy);
  const response = NextResponse.next({ request: { headers } });
  response.headers.set('Content-Security-Policy', policy);
  return response;
}

export const config = { matcher: ['/((?!api|_next/static|_next/image|world/|favicon.ico).*)'] };
