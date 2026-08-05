import Link from 'next/link';
import { SITE } from '@/lib/site';
import { SOCIALS } from '@/lib/socials';

export default function Footer() {
  return (
    <footer className="fl-footer">
      <div className="fl-footer__hairline" />
      <div className="fl-footer__grid">
        <div>
          <span className="serif" style={{ fontSize: 26, color: 'var(--ink)' }}>
            Цветок в букет
          </span>
          <p className="fl-footer__tag">
            Авторские букеты, гелиевые шары и декор. Мы не копируем свои работы —
            каждый букет собираем как единственный.
          </p>
          <div style={{ display: 'flex', gap: 14, marginTop: 18 }}>
            {SOCIALS.map((s) => (
              <a
                key={s.label}
                href={s.href}
                target="_blank"
                rel="noopener noreferrer"
                aria-label={s.label}
                data-hover
                style={{ color: 'var(--ink-3)' }}
              >
                {s.icon}
              </a>
            ))}
          </div>
        </div>
        <div>
          <div className="eyebrow">Магазин</div>
          <ul className="fl-footer__list">
            <li><Link href="/catalog">Каталог</Link></li>
            <li><Link href="/shipping">Доставка и оплата</Link></li>
            <li><Link href="/checkout">Оформить заказ</Link></li>
          </ul>
        </div>
        <div>
          <div className="eyebrow">Информация</div>
          <ul className="fl-footer__list">
            <li><Link href="/offer">Публичная оферта</Link></li>
            <li><Link href="/privacy">Конфиденциальность</Link></li>
            <li><Link href="/cookies">Политика cookie</Link></li>
          </ul>
        </div>
        <div>
          <div className="eyebrow">Связаться с нами</div>
          <ul className="fl-footer__list">
            {SITE.addresses.map((a) => (
              <li key={a}>{a}</li>
            ))}
            <li>{SITE.hours}</li>
            <li><a href={SITE.phoneHref}>{SITE.phoneDisplay}</a></li>
          </ul>
        </div>
      </div>
      <div className="fl-footer__bottom">
        <span>&copy; {SITE.name}, {new Date().getFullYear()}</span>
        <span className="mono">{SITE.url.replace(/^https?:\/\//, '')}</span>
      </div>
    </footer>
  );
}
