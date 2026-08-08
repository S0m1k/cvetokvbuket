import { NextRequest, NextResponse } from 'next/server';
import {
  ADMIN_ACCESS_COOKIE,
  ADMIN_REFRESH_COOKIE,
  logoutRequest,
} from '@/lib/adminSession';

// Выход из системы — ТОЛЬКО POST (из формы-кнопки «Выйти»).
//
// Раньше это был GET за ссылкой <Link>, и Next.js предзагружал ссылку, как
// только она попадала на экран, — GET срабатывал сам и молча разлогинивал
// кассира. На вкладке «Ещё» ссылка выхода соседствует с кнопкой открытия
// смены, поэтому флорист заходил открыть смену и тут же терял сессию
// (боевой инцидент 2026-08-08). Формы не предзагружаются, а GET ниже больше
// не имеет побочных эффектов.
export async function POST(request: NextRequest) {
  const refreshToken = request.cookies.get(ADMIN_REFRESH_COOKIE)?.value;
  if (refreshToken) {
    try {
      await logoutRequest(refreshToken);
    } catch {
      // Выход должен срабатывать локально даже при недоступном бэкенде.
    }
  }
  // 303: после POST браузер переходит на логин обычным GET.
  const response = NextResponse.redirect(new URL('/admin/login', request.url), 303);
  response.cookies.delete(ADMIN_ACCESS_COOKIE);
  response.cookies.delete(ADMIN_REFRESH_COOKIE);
  return response;
}

// GET без побочных эффектов: случайный переход/предзагрузка просто уводит на
// логин, сессию НЕ трогает.
export async function GET(request: NextRequest) {
  return NextResponse.redirect(new URL('/admin/login', request.url));
}
