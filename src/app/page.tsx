import type { Metadata } from 'next';
import Link from 'next/link';
import HeroCarousel from '@/components/HeroCarousel';
import Reveal from '@/components/Reveal';
import MaskImage from '@/components/MaskImage';
import Ticker from '@/components/Ticker';
import RecipeCard from '@/components/RecipeCard';
import { Recipe, RecipeCategory } from '@/types';
import { orderCategories, FALLBACK_CATEGORY_TITLES } from '@/lib/categoryOrder';
import { SITE, DELIVERY, FAQ } from '@/lib/site';
import { SOCIALS } from '@/lib/socials';

export const metadata: Metadata = {
  title: `${SITE.name} — доставка цветов в Санкт-Петербурге | Авторские букеты`,
  description: `Авторские букеты, гелиевые шары, вазы и декор с доставкой по СПб. Студия «${SITE.name}»: ${SITE.addresses.join(' и ')}. Ежедневно ${SITE.hoursShort}.`,
  openGraph: {
    title: `${SITE.name} — доставка цветов в Санкт-Петербурге`,
    description: 'Авторские букеты с доставкой. Мы не копируем свои работы — каждый букет единственный.',
    url: SITE.url,
    type: 'website',
  },
};

const API_URL = process.env.API_INTERNAL_URL || process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

async function getCategories(): Promise<RecipeCategory[]> {
  try {
    const res = await fetch(`${API_URL}/api/recipe-categories`, { next: { revalidate: 300 } });
    if (!res.ok) return [];
    const json = await res.json();
    return json.data || [];
  } catch {
    return [];
  }
}

async function getRecipes(): Promise<Recipe[]> {
  try {
    const res = await fetch(`${API_URL}/api/recipes`, { next: { revalidate: 120 } });
    if (!res.ok) return [];
    const json = await res.json();
    return json.data || [];
  } catch {
    return [];
  }
}

export default async function HomePage() {
  const [categories, recipes] = await Promise.all([getCategories(), getRecipes()]);
  const orderedCategories = orderCategories(categories);
  // Предзаказные позиции (редкие цветы) не попадают в «Популярное» — лента
  // должна продавать то, что можно получить сегодня.
  const popular = recipes
    .filter((r) => !(r.attributes.description || '').toLowerCase().includes('предзаказ'))
    .slice(0, 10);

  return (
    <div style={{ background: 'var(--paper)', color: 'var(--ink)' }}>
      {/* Hero photo carries no text by design — keep the page's h1 for search engines and screen readers. */}
      <h1 className="sr-only">
        {SITE.name} — доставка цветов в Санкт-Петербурге. Авторские букеты, гелиевые шары, вазы и декор.
      </h1>
      {/* HERO — фото + панель (заказ / мессенджеры) */}
      <HeroCarousel />

      {/* КАТЕГОРИИ — активные кнопки под фото */}
      <section className="home-cats" aria-label="Категории каталога">
        <Reveal kind="up">
          <div className="home-cats__row">
            {orderedCategories.length > 0
              ? orderedCategories.map((c) => (
                  <Link
                    key={c.id}
                    href={`/catalog?category=${encodeURIComponent(c.id)}`}
                    className="cat-pill display"
                    data-hover
                  >
                    {c.attributes.title}
                  </Link>
                ))
              : FALLBACK_CATEGORY_TITLES.map((title) => (
                  <Link key={title} href="/catalog" className="cat-pill display" data-hover>
                    {title}
                  </Link>
                ))}
          </div>
        </Reveal>
        <Reveal kind="up" delay={120}>
          <Link href="/catalog" className="btn btn--filled home-cats__all" data-hover>
            Смотреть каталог
            <svg width="14" height="14" viewBox="0 0 14 14" fill="none" aria-hidden="true"><path d="M1 7H13M13 7L8 2M13 7L8 12" stroke="currentColor"/></svg>
          </Link>
        </Reveal>
      </section>

      {/* ЯКОРНАЯ НАВИГАЦИЯ по разделам */}
      <nav className="home-subnav" aria-label="Разделы страницы">
        <a href="#about" data-hover>О нас</a>
        <span className="home-subnav__dot">·</span>
        <a href="#popular" data-hover>Популярные букеты</a>
        <span className="home-subnav__dot">·</span>
        <a href="#faq" data-hover>Вопросы</a>
        <span className="home-subnav__dot">·</span>
        <a href="#contacts" data-hover>Контакты</a>
      </nav>

      {/* О НАС */}
      <section className="ed-story" id="about">
        <div className="ed-story__media">
          <MaskImage
            src="/products/13086710_0_6b9e70629916.jpg"
            alt={`Авторская композиция — студия «${SITE.name}»`}
            aspect="4/5"
          />
          <div className="ed-story__caption mono">
            &darr; {SITE.addresses[0]} &middot; студия
          </div>
        </div>
        <div className="ed-story__copy">
          <Reveal kind="up">
            <div className="eyebrow">&mdash; О нас</div>
          </Reveal>
          <Reveal kind="up" delay={120}>
            <h2 className="ed-story__title display">
              Каждый букет&nbsp;&mdash;<br />единственный <em>в&nbsp;своём роде</em>
            </h2>
          </Reveal>
          <Reveal kind="up" delay={200}>
            <p className="ed-story__lede">
              «{SITE.name}»&nbsp;&mdash; цветочная студия в&nbsp;Приморском районе Петербурга.
              Все букеты на&nbsp;сайте&nbsp;&mdash; авторские: мы&nbsp;не&nbsp;копируем свои
              работы, а&nbsp;создаём уникальное произведение для каждого клиента,
              вкладывая частичку своей души.
            </p>
          </Reveal>
          <Reveal kind="up" delay={280}>
            <p className="ed-story__sub display">Почему нам доверяют?</p>
            <ul className="ed-story__bullets">
              <li>Работаем только со&nbsp;свежими цветами и&nbsp;проверенными поставщиками.</li>
              <li>Если каких-то цветов нет в&nbsp;наличии&nbsp;&mdash; подберём и&nbsp;согласуем достойную замену, сохранив гамму и&nbsp;настроение букета.</li>
              <li>Отправляем букеты в&nbsp;аквабоксе и&nbsp;удобной переноске.</li>
              <li>Подтверждаем заказ в&nbsp;течение 15&nbsp;минут и&nbsp;присылаем фото готового букета.</li>
              <li>Кроме букетов&nbsp;&mdash; гелиевые шары, вазы, свечи и&nbsp;декор к&nbsp;любому поводу.</li>
              <li>Редкие цветы (пионы, эустома, ромашки)&nbsp;&mdash; привезём под ваш запрос по&nbsp;предзаказу.</li>
            </ul>
          </Reveal>
          <Reveal kind="up" delay={360}>
            <Link href="/catalog" className="btn" data-hover style={{ marginTop: 32 }}>
              Смотреть каталог
              <svg width="14" height="14" viewBox="0 0 14 14" fill="none"><path d="M1 7H13M13 7L8 2M13 7L8 12" stroke="currentColor"/></svg>
            </Link>
          </Reveal>
        </div>
      </section>

      {/* TICKER — живой разделитель */}
      <Ticker items={['Букеты и композиции', 'Гелиевые шары', 'Вазы и декор', 'Пионы по предзаказу', 'Доставка по СПб']} speed={22} />

      {/* ПОПУЛЯРНЫЕ БУКЕТЫ — боковая лента */}
      {popular.length > 0 && (
        <section id="popular" className="home-popular">
          <div className="home-popular__head">
            <Reveal kind="up">
              <div className="eyebrow">&mdash; Каталог</div>
              <h2 className="home-popular__title display">Популярные букеты</h2>
            </Reveal>
            <Reveal kind="fade" delay={120}>
              <Link href="/catalog" className="ed-catalog__all" data-hover>
                Весь каталог
                <svg width="14" height="14" viewBox="0 0 14 14" fill="none"><path d="M1 7H13M13 7L8 2M13 7L8 12" stroke="currentColor"/></svg>
              </Link>
            </Reveal>
          </div>
          <div className="pop-ribbon" role="list">
            {popular.map((r, i) => (
              <div className="pop-ribbon__item" role="listitem" key={r.id}>
                <RecipeCard recipe={r} index={i} />
              </div>
            ))}
          </div>
        </section>
      )}

      {/* ДОСТАВКА — три условия */}
      <section className="home-delivery" aria-label="Условия доставки" style={{ maxWidth: 1500, margin: '0 auto', padding: '72px 40px 24px' }}>
        <Reveal kind="up">
          <div className="eyebrow">&mdash; Доставка</div>
          <h2 className="display" style={{ fontSize: 'clamp(34px, 4vw, 56px)', margin: '14px 0 36px' }}>
            Бережно и&nbsp;вовремя
          </h2>
        </Reveal>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: 20 }}>
          {[
            { t: 'Способ доставки', d: DELIVERY.method },
            { t: 'Временные интервалы', d: DELIVERY.intervals },
            { t: 'Самовывоз', d: DELIVERY.pickup },
          ].map((c, i) => (
            <Reveal key={c.t} kind="up" delay={i * 120}>
              <div style={{ background: 'var(--paper-2)', border: '1px solid var(--line-2)', padding: '28px 26px', height: '100%' }}>
                <div className="serif" style={{ fontSize: 22, marginBottom: 12 }}>{c.t}</div>
                <p style={{ color: 'var(--ink-2)', lineHeight: 1.65, fontSize: 15 }}>{c.d}</p>
              </div>
            </Reveal>
          ))}
        </div>
        <Reveal kind="up" delay={160}>
          <p style={{ color: 'var(--ink-3)', fontSize: 14, marginTop: 18 }}>
            {DELIVERY.pricing}{' '}
            <Link href="/shipping" data-hover style={{ color: 'var(--ink)', textDecoration: 'underline' }}>
              Подробнее о доставке и оплате
            </Link>
          </p>
        </Reveal>
      </section>

      {/* ПОПУЛЯРНЫЕ ВОПРОСЫ */}
      <section id="faq" className="home-faq" style={{ maxWidth: 900, margin: '0 auto', padding: '72px 40px' }}>
        <Reveal kind="up">
          <div className="eyebrow" style={{ textAlign: 'center' }}>&mdash; FAQ</div>
          <h2 className="display" style={{ fontSize: 'clamp(34px, 4vw, 56px)', textAlign: 'center', margin: '14px 0 40px' }}>
            Популярные вопросы
          </h2>
        </Reveal>
        <div>
          {FAQ.map((f, i) => (
            <Reveal key={f.q} kind="up" delay={i * 80}>
              <details
                style={{ borderBottom: '1px solid var(--line)', padding: '4px 0' }}
                {...(i === 0 ? { open: true } : {})}
              >
                <summary
                  className="serif"
                  data-hover
                  style={{ fontSize: 20, padding: '18px 8px', cursor: 'pointer', listStyle: 'none', color: 'var(--ink)' }}
                >
                  {f.q}
                </summary>
                <p style={{ color: 'var(--ink-2)', lineHeight: 1.7, padding: '0 8px 20px', maxWidth: '70ch' }}>
                  {f.a}
                </p>
              </details>
            </Reveal>
          ))}
        </div>
      </section>

      {/* КАК НАС НАЙТИ — Яндекс карта */}
      <section id="contacts" className="home-contacts" style={{ maxWidth: 1500, margin: '0 auto' }}>
        <Reveal kind="up">
          <div className="eyebrow">&mdash; Как нас найти</div>
          <h2 className="display" style={{ fontSize: 'clamp(38px, 5vw, 72px)', margin: '16px 0', lineHeight: 1.05 }}>
            {SITE.addresses[0]}<br />
            <em style={{ fontStyle: 'normal', color: 'var(--plum)' }}>и {SITE.addresses[1]}</em>
          </h2>
          <p style={{ color: 'var(--ink-2)', fontSize: 17, maxWidth: '52ch', margin: '0 0 16px' }}>
            {SITE.city}, {SITE.district}. {SITE.hours}.
          </p>
          <p style={{ color: 'var(--ink-2)', fontSize: 17, maxWidth: '52ch', margin: '0 0 24px' }}>
            Связаться с&nbsp;нами:{' '}
            <a href={SITE.phoneHref} data-hover style={{ color: 'inherit' }}>{SITE.phoneDisplay}</a>
          </p>
          <div style={{ display: 'flex', gap: 12, margin: '0 0 40px' }}>
            {SOCIALS.map((s) => (
              <a
                key={s.label}
                href={s.href}
                className="fl-social"
                target="_blank"
                rel="noopener noreferrer"
                aria-label={s.label}
                data-hover
              >
                {s.icon}
              </a>
            ))}
          </div>
        </Reveal>
        <Reveal kind="fade" delay={120}>
          <div className="contacts-map" style={{ position: 'relative', overflow: 'hidden', background: 'var(--bone)', border: '1px solid var(--line)' }}>
            <iframe
              src={SITE.mapWidget}
              title={`${SITE.name} на Яндекс Картах`}
              width="100%"
              height="100%"
              style={{ border: 0, display: 'block', filter: 'grayscale(0.2)' }}
              loading="lazy"
              allowFullScreen
            />
            <div className="mono" style={{
              position: 'absolute', left: 0, right: 0, bottom: 0,
              background: 'var(--paper)', padding: '14px 24px',
              display: 'flex', justifyContent: 'space-between', gap: 16,
              fontSize: 11, color: 'var(--ink-3)', letterSpacing: '0.08em',
              borderTop: '1px solid var(--line)'
            }}>
              <span>Данные Яндекс Карт</span>
              <a href={SITE.mapLink} target="_blank" rel="noopener" data-hover style={{ color: 'var(--ink-3)', textDecoration: 'none' }}>
                Открыть в Яндекс Картах &rarr;
              </a>
            </div>
          </div>
        </Reveal>
      </section>

      {/* CTA */}
      <section className="ed-cta">
        <Reveal kind="up">
          <div className="ed-cta__inner">
            <h2 className="ed-cta__t display">
              Хотите букет<br />
              <em>не&nbsp;как у&nbsp;всех?</em>
            </h2>
            <p className="ed-cta__p">
              Напишите нам в&nbsp;WhatsApp или Telegram&nbsp;&mdash; обсудим повод,
              цвет и&nbsp;настроение. Соберём что-то ваше.
            </p>
            <div style={{ display: 'flex', gap: 14, justifyContent: 'center', flexWrap: 'wrap' }}>
              <a href={SITE.whatsapp} target="_blank" rel="noopener noreferrer" className="btn btn--filled" data-hover style={{ borderColor: 'var(--paper)', background: 'var(--paper)', color: 'var(--ink)' }}>
                WhatsApp
              </a>
              <a href={SITE.telegram} target="_blank" rel="noopener noreferrer" className="btn" data-hover style={{ borderColor: 'var(--paper)', color: 'var(--paper)' }}>
                Telegram
              </a>
              <a href={SITE.phoneHref} className="btn" data-hover style={{ borderColor: 'var(--paper)', color: 'var(--paper)' }}>
                {SITE.phoneDisplay}
              </a>
            </div>
          </div>
        </Reveal>
      </section>
    </div>
  );
}
