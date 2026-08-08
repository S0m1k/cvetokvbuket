import { NextRequest, NextResponse } from 'next/server';
import {
  ADMIN_ACCESS_COOKIE,
  ADMIN_REFRESH_COOKIE,
  accessCookie,
  refreshCookie,
  refreshRequest,
  extractTokens,
  accessTokenExpired,
} from '@/lib/adminSession';

const LOGIN_PATH = '/admin/login';
// Reachable without a valid session: the login page and the logout handler
// (logout must be able to clear cookies even if the session already expired).
// build-id тоже публичный: планшет сверяет версию билда даже с истёкшей
// сессией — иначе протухшая вкладка не смогла бы понять, что пора обновиться.
const PUBLIC_ADMIN_PATHS = new Set([LOGIN_PATH, '/admin/logout', '/admin/api/build-id']);

export async function middleware(request: NextRequest) {
  if (PUBLIC_ADMIN_PATHS.has(request.nextUrl.pathname)) {
    return NextResponse.next();
  }

  const access = request.cookies.get(ADMIN_ACCESS_COOKIE)?.value;
  if (access && !accessTokenExpired(access)) {
    return NextResponse.next();
  }

  const refresh = request.cookies.get(ADMIN_REFRESH_COOKIE)?.value;
  if (refresh) {
    const rotated = await tryRefresh(request, refresh);
    if (rotated) return rotated;
  }

  return redirectToLogin(request);
}

// Rotate the refresh token via the backend. On success, forward the new access
// token to the downstream server components (via request cookies) and persist
// both rotated tokens in the browser (via response cookies).
async function tryRefresh(
  request: NextRequest,
  refresh: string
): Promise<NextResponse | null> {
  try {
    const res = await refreshRequest(refresh);
    if (!res.ok) return null;
    const tokens = extractTokens(await res.json().catch(() => null));
    if (!tokens) return null;

    request.cookies.set(ADMIN_ACCESS_COOKIE, tokens.accessToken);
    request.cookies.set(ADMIN_REFRESH_COOKIE, tokens.refreshToken);
    const response = NextResponse.next({ request });
    response.cookies.set(accessCookie(tokens.accessToken, tokens.expireAt));
    response.cookies.set(refreshCookie(tokens.refreshToken));
    return response;
  } catch {
    return null;
  }
}

function redirectToLogin(request: NextRequest): NextResponse {
  // Запросы данных (/admin/api/*) редиректить нельзя: браузер повторит POST
  // на страницу логина, получит 405 с HTML, и касса покажет «Не удалось
  // провести продажу» вместо «сессия истекла». Отвечаем честной 401 —
  // клиентский код показывает detail пользователю как есть.
  // Куки здесь НЕ трогаем. Refresh-токен одноразовый: при протухшем access
  // параллельные запросы гонятся за одной ротацией — победитель ставит новые
  // куки, а ответы проигравших приходят позже. Если проигравший сотрёт куки,
  // он уничтожит СВЕЖУЮ сессию победителя — планшет попадал в петлю
  // «перезашёл → тут же снова разлогинен». Стирание кук — только в /admin/logout.
  if (request.nextUrl.pathname.startsWith('/admin/api/')) {
    return NextResponse.json(
      { detail: 'Сессия истекла — войдите в систему заново' },
      { status: 401 }
    );
  }

  const url = request.nextUrl.clone();
  url.pathname = LOGIN_PATH;
  url.search = '';
  // За реверс-прокси request.nextUrl указывает на внутренний адрес
  // (localhost:3000) — редирект уводил бы браузер с сайта. Восстанавливаем
  // внешний origin из заголовков запроса.
  const host = request.headers.get('x-forwarded-host') || request.headers.get('host');
  if (host) {
    const proto = request.headers.get('x-forwarded-proto');
    if (proto) url.protocol = `${proto}:`;
    // Сначала обнулить порт: присваивание host без порта НЕ сбрасывает
    // прежний (WHATWG URL) — иначе наружу утекает :3000.
    url.port = '';
    url.host = host;
  }
  return NextResponse.redirect(url);
}

export const config = {
  matcher: ['/admin/:path*'],
};
