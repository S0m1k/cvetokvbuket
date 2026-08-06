import { redirect } from 'next/navigation';

// Голый /admin — не экран, а вход в панель: ведём на первый рабочий раздел.
// Неавторизованного посетителя перехватит middleware и уведёт на /admin/login.
export default function AdminIndexPage() {
  redirect('/admin/retail-stores');
}
