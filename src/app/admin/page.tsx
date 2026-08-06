import { redirect } from 'next/navigation';

// Голый /admin — не экран, а вход в панель: ведём на первый рабочий раздел.
// Неавторизованного посетителя перехватит middleware и уведёт на /admin/login.
// force-dynamic обязателен: статически запечённый redirect() отдаёт 307 без
// Location-заголовка, и переход работает только через клиентский рантайм Next.
export const dynamic = 'force-dynamic';

export default function AdminIndexPage() {
  redirect('/admin/retail-stores');
}
