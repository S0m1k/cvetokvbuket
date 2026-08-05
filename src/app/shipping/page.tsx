import Link from 'next/link';
import Reveal from '@/components/Reveal';
import { SITE, DELIVERY } from '@/lib/site';

export const metadata = {
  title: `Доставка букетов по Санкт-Петербургу — ${SITE.name} | Условия и оплата`,
  description: `Доставка цветов и букетов по СПб ежедневно с 10:00 до 21:00 курьерами Яндекса. Оплата картой, по ссылке или QR. Самовывоз — Богатырский пр-т, 25к1 и Гаккелевская ул., 22к1. ${SITE.name}.`,
  openGraph: {
    title: `Доставка букетов по СПб — ${SITE.name}`,
    description: 'Доставка цветов ежедневно с 10:00 до 21:00 курьерами Яндекса. Самовывоз из двух студий в Приморском районе.',
    url: `${SITE.url}/shipping`,
    type: 'website' as const,
  },
};

const faqs = [
  { q: 'Как осуществляется доставка?', a: `${DELIVERY.method}. ${DELIVERY.intervals}` },
  { q: 'Сколько стоит доставка?', a: DELIVERY.pricing },
  { q: 'Можно ли забрать заказ самостоятельно?', a: DELIVERY.pickup },
  { q: 'Как оплатить заказ?', a: 'На сайте доступна оплата картой, по ссылке и по QR-коду через защищённый эквайринг Т-Банка. После оформления заказа мы свяжемся с вами в течение 15 минут для подтверждения и просчёта стоимости доставки.' },
  { q: 'Что если букет не понравится?', a: 'Если у вас есть претензии к букету, свяжитесь с нами в течение 24 часов после получения с фотографией — мы обязательно решим вопрос.' },
];

export default function ShippingPage() {
  return (
    <div className="pg-root">
      {/* Hero */}
      <section className="pg-ship__hero">
        <Reveal kind="up"><div className="eyebrow">&mdash; Доставка и оплата</div></Reveal>
        <Reveal kind="up" delay={120}>
          <h1 className="pg-ship__title">
            Доставка<br />и&nbsp;<em>оплата</em>.
          </h1>
        </Reveal>
      </section>

      {/* Intro */}
      <section className="pg-ship__intro">
        <Reveal kind="up">
          <p className="pg-ship__intro-lede serif">
            Мы&nbsp;доставляем заказы ежедневно <em>с&nbsp;10:00 до&nbsp;21:00</em>.
          </p>
        </Reveal>
        <Reveal kind="up" delay={120}>
          <p className="pg-ship__intro-p">
            Доставку выполняют курьеры Яндекса на&nbsp;машине. Интервал при&nbsp;оформлении заказа
            на&nbsp;сайте&nbsp;&mdash; 1&nbsp;час. Возможна доставка к&nbsp;точному времени
            по&nbsp;согласованию с&nbsp;менеджером.
          </p>
        </Reveal>
        <Reveal kind="up" delay={200}>
          <p className="pg-ship__intro-p">
            Стоимость доставки рассчитывается индивидуально в&nbsp;зависимости
            от&nbsp;отдалённости адреса, времени доставки и&nbsp;загруженности дорог.
            После оформления заказа мы&nbsp;свяжемся с&nbsp;вами в&nbsp;течение 15&nbsp;минут
            для подтверждения и&nbsp;просчёта стоимости.
          </p>
        </Reveal>
        <Reveal kind="up" delay={280}>
          <div className="pg-ship__note">
            <span className="mono">&mdash; самовывоз</span>
            <p>
              Самовывоз&nbsp;&mdash; бесплатно. Заберите заказ в&nbsp;студии:
              Богатырский пр-т,&nbsp;25к1 или Гаккелевская&nbsp;ул.,&nbsp;22к1.
            </p>
          </div>
        </Reveal>
      </section>

      {/* Payment */}
      <section className="pg-ship__pay">
        <Reveal kind="up">
          <div className="eyebrow">&mdash; Оплата</div>
          <h3 className="pg-ship__pay-t serif">Картой, по&nbsp;ссылке или&nbsp;QR-коду</h3>
        </Reveal>
        <Reveal kind="up" delay={120}>
          <p className="pg-ship__pay-lede">
            На&nbsp;сайте доступна оплата картой, по&nbsp;ссылке и&nbsp;по&nbsp;QR-коду
            через защищённый эквайринг Т-Банка.
          </p>
        </Reveal>
      </section>

      {/* Support */}
      <section className="pg-ship__support">
        <div>
          <Reveal kind="up">
            <div className="eyebrow">&mdash; Техническая поддержка</div>
            <h3 className="pg-ship__sup-t serif">
              С&nbsp;10:00 до&nbsp;21:00<br />мы&nbsp;<em>на&nbsp;связи</em>.
            </h3>
          </Reveal>
        </div>
        <div>
          <Reveal kind="up" delay={120}>
            <p className="pg-ship__sup-p">
              Поможем определиться с&nbsp;выбором, обговорить детали заказа
              и&nbsp;решить любую проблему.
            </p>
            <div className="pg-ship__sup-lks">
              <a href={SITE.phoneHref} className="btn btn--filled" data-hover>{SITE.phoneDisplay}</a>
              <Link href="/catalog" className="btn" data-hover>Каталог</Link>
            </div>
          </Reveal>
        </div>
      </section>

      {/* FAQ */}
      <section className="pg-ship__faq">
        <Reveal kind="up">
          <div className="eyebrow">&mdash; Вопросы</div>
          <h3 className="serif">Частые <em style={{ fontStyle: 'italic', color: 'var(--plum)' }}>вопросы</em></h3>
        </Reveal>
        <div className="pg-ship__faq-list">
          {faqs.map((faq, i) => (
            <Reveal key={i} kind="up" delay={i * 80}>
              <details className="pg-ship__faq-item">
                <summary>
                  <span className="serif">{faq.q}</span>
                  <span className="pg-ship__faq-chev">+</span>
                </summary>
                <p>{faq.a}</p>
              </details>
            </Reveal>
          ))}
        </div>
      </section>
    </div>
  );
}
