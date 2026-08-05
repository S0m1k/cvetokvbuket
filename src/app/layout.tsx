import type { Metadata, Viewport } from 'next';
import { Forum, Inter } from 'next/font/google';
import './globals.css';
import SiteChrome from '@/components/SiteChrome';
import { SITE } from '@/lib/site';

// Фирменная пара с таплинка клиента: Forum (заголовки) + Inter (текст).
const serif = Forum({
  subsets: ['cyrillic', 'latin'],
  weight: '400',
  variable: '--font-serif',
  display: 'swap',
});

const sans = Inter({
  subsets: ['cyrillic', 'latin'],
  weight: ['300', '400', '500', '600', '700'],
  variable: '--font-sans',
  display: 'swap',
});

export const metadata: Metadata = {
  title: {
    default: `${SITE.name} — доставка цветов в Санкт-Петербурге`,
    template: `%s | ${SITE.name}`,
  },
  description: `Авторские букеты с доставкой по Санкт-Петербургу. Студия «${SITE.name}»: свежие цветы, гелиевые шары, вазы и декор. ${SITE.addresses.join(' и ')}.`,
  metadataBase: new URL(SITE.url),
  openGraph: {
    siteName: SITE.name,
    locale: 'ru_RU',
    type: 'website',
  },
  robots: {
    index: true,
    follow: true,
  },
};

export const viewport: Viewport = {
  width: 'device-width',
  initialScale: 1,
  maximumScale: 5,
};

const jsonLd = {
  '@context': 'https://schema.org',
  '@type': 'FlowerShop',
  name: SITE.name,
  description: 'Авторские букеты, гелиевые шары и декор с доставкой по Санкт-Петербургу.',
  url: SITE.url,
  telephone: SITE.phoneE164,
  address: SITE.addresses.map((street) => ({
    '@type': 'PostalAddress',
    streetAddress: street,
    addressLocality: SITE.city,
    addressCountry: 'RU',
  })),
  openingHoursSpecification: {
    '@type': 'OpeningHoursSpecification',
    dayOfWeek: ['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday'],
    opens: '10:00',
    closes: '21:00',
  },
  priceRange: '₽₽',
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ru" className={`${serif.variable} ${sans.variable}`}>
      <head>
        <script
          type="application/ld+json"
          dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd) }}
        />
      </head>
      <body className="min-h-screen flex flex-col" style={{ fontFamily: 'var(--font-sans), Inter, -apple-system, sans-serif' }}>
        <SiteChrome>{children}</SiteChrome>
      </body>
    </html>
  );
}
