# Клиент «Цветок в букет» — инсталляция и деплой

## Боевой стенд (развёрнут 2026-08-06)

| | |
|---|---|
| Домен | https://cvetokvbuket.webtm.ru (TLS от Caddy, авто-продление) |
| VPS | 80.90.188.120, Ubuntu 24.04, 2 vCPU / 4 ГБ / 48 ГБ |
| Код | `/var/www/cvetok` ← github.com/S0m1k/cvetokvbuket, ветка `main` |
| Процессы | pm2: `cvetok-api` (uvicorn :8000), `cvetok-front` (next :3000, только 127.0.0.1); автозапуск через `pm2-root.service` |
| БД | PostgreSQL 16, база/пользователь `cvetok` (пароль только в `backend/.env`, chmod 600) |
| Админка | https://cvetokvbuket.webtm.ru/admin (логин/пароль — `/root/cvetok-admin.txt` на сервере, chmod 600) |
| SSH | ключ `~/.ssh/cvetok_vps` на машине разработчика |

Обновление после пуша в GitHub:

```bash
cd /var/www/cvetok && git pull \
  && backend/venv/bin/pip install -q -r backend/requirements.txt \
  && (cd backend && venv/bin/python -m alembic upgrade head) \
  && npm ci && npm run build \
  && pm2 restart cvetok-api cvetok-front
```

Важно про pm2: uvicorn запускается с `--interpreter none`, иначе pm2 пытается
выполнить его как Node-скрипт и процесс уходит в рестарт-луп.

Первая клиентская инсталляция floree CRM: **независимая копия бэка** (полный
клон Posiflora-CRM: каталог, заказы, клиенты, POS, аналитика, админка) +
**витрина** под брендом клиента. Вендорская Посифлора не используется вообще —
`CATALOG_SOURCE=local` переключает витринные эндпоинты на собственную БД.

- Старый сайт клиента: https://taplink.cc/cvetokvbuket (спарсен полностью,
  53 товара / 3 категории / 79 фото → `backend/seeds/cvetokvbuket/catalog.json`
  и `public/products/`)
- Терминал: **AQSI** (интеграция уже в бэке: `services/aqsi.py`, env `AQSI_*`)
- Эквайринг: **Т-Банк** (`services/tbank.py`, вебхук `/api/payments/webhook`)
- Контакты клиента: +7 981 008-93-94, WhatsApp/Telegram `@cvetokvbuket`,
  студии: Богатырский пр-т 25к1 и Гаккелевская 22к1 (СПб)

## Архитектура на VPS клиента

```
Caddy (443, домен клиента)
 ├── /api/*      → FastAPI :8000  (uvicorn app.main:app — ВАЖНО: не main:app)
 └── /*          → Next.js :3000  (витрина + /admin SPA + /products статика)
PostgreSQL 15+  (или SQLite на самом старте)
```

## Установка с нуля (Ubuntu 22.04+)

```bash
# 1. Система
apt update && apt install -y python3.12 python3.12-venv nodejs npm postgresql caddy
npm i -g pm2

# 2. Код
git clone <repo> /var/www/cvetok && cd /var/www/cvetok
git checkout claude/crm-first-client-version-5f30a9

# 3. БД
sudo -u postgres createuser cvetok -P && sudo -u postgres createdb cvetok -O cvetok

# 4. Backend
cd backend && python3.12 -m venv venv && venv/bin/pip install -r requirements.txt
cp .env.example .env   # заполнить: см. таблицу ниже
venv/bin/python -m alembic upgrade head
# Каталог клиента (идемпотентно, можно перезапускать):
venv/bin/python -m app.scripts.seed_client_catalog seeds/cvetokvbuket/catalog.json \
  --assets-base-url https://ДОМЕН/products
# Доступ в админку:
venv/bin/python -m app.scripts.create_worker admin '<пароль>' --name "Имя владельца"
pm2 start "venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000" --name cvetok-api

# 5. Frontend
cd .. && npm ci
cat > .env.local <<EOF
NEXT_PUBLIC_API_URL=https://ДОМЕН
API_INTERNAL_URL=http://127.0.0.1:8000
NEXT_PUBLIC_SITE_URL=https://ДОМЕН
EOF
npm run build
pm2 start "npx next start -p 3000" --name cvetok-front
pm2 save && pm2 startup
```

Caddyfile (`/etc/caddy/Caddyfile`):

```
ДОМЕН {
    handle /api/admin/* {
        reverse_proxy 127.0.0.1:3000
    }
    handle /api/* {
        reverse_proxy 127.0.0.1:8000
    }
    handle {
        reverse_proxy 127.0.0.1:3000
    }
}
```

Два подводных камня в этом конфиге:

1. **`/api/admin/*` обязан идти в Next, а не в бэкенд.** Форма входа в админку
   постит на `/api/admin/session` — это роут Next.js (`src/app/api/admin/session/`),
   он обменивает логин/пароль на httpOnly-куки. Если отдать его FastAPI, вход
   молча ломается с 404 (`Server: uvicorn` в ответе — верный признак).
2. **`/api` НЕ срезается**: бэкенд сам живёт под префиксом `/api`
   (`/api/recipes`, `/api/orders`, `/api/v1/...`). Фронт зовёт
   `${NEXT_PUBLIC_API_URL}/api/...`, поэтому `NEXT_PUBLIC_API_URL` — **голый
   origin без /api**.

## Backend .env

| Ключ | Значение для клиента |
|---|---|
| `DATABASE_URL` | `postgresql+asyncpg://cvetok:...@localhost:5432/cvetok` |
| `CATALOG_SOURCE` | `local` — витрина и заказы из своей БД, Посифлора не нужна |
| `SHOP_TITLE` | `Цветок в букет` (назначение платежа ТБанк) |
| `TBANK_TERMINAL_KEY` / `TBANK_SECRET_KEY` | можно оставить пустыми — владелец задаёт их из админки (`/admin/shop-settings`, секция «Оплата и касса»); env — фолбэк |
| `FRONTEND_URL` | `https://ДОМЕН` (CORS + success/fail редиректы) |
| `JWT_SECRET` | длинная случайная строка (`openssl rand -hex 32`) |
| `REDIS_URL` | опционально; без него refresh-токены в памяти процесса |
| `AQSI_API_KEY` / `AQSI_DEVICE_ID` | тоже настраиваются из админки («Оплата и касса»); пусто и там, и в env = фискализация выключена |
| `POSIFLORA_*` | **не нужны** при `CATALOG_SOURCE=local` |

## Реквизиты из админки

`/admin/shop-settings` → «Оплата и касса»: TerminalKey/пароль Т-Банка и
API-ключ/ID кассы aQsi задаёт сам владелец. Значения хранятся в singleton
`shop_settings` (миграция 0023), применяются сразу (читаются на каждый
платёжный запрос), секреты API наружу не отдаёт (только флаг «сохранён»).
Пусто в БД = фолбэк на `.env` (`services/credentials.py`).

## Сертификаты Минцифры (обязательно для Т-Банка)

T-API отдаёт цепочку Russian Trusted Root/Sub CA — их нет ни в системном
хранилище Ubuntu, ни в бандле certifi, который httpx использует по умолчанию.
Без настройки любой платёж падает с
`[SSL: CERTIFICATE_VERIFY_FAILED] self-signed certificate in certificate chain`.

Переменные окружения (`SSL_CERT_FILE`, `REQUESTS_CA_BUNDLE`) на httpx **не
действуют** — путь передаётся клиенту явно через настройку `CA_BUNDLE`
(`app/services/http_ssl.py`).

Как это собрано на сервере:

```bash
mkdir -p /etc/ssl/russian-trusted && cd /etc/ssl/russian-trusted
curl -sS -o root.cer https://gu-st.ru/content/Other/doc/russian_trusted_root_ca.cer
curl -sS -o sub.cer  https://gu-st.ru/content/Other/doc/russian_trusted_sub_ca.cer
# .cer бывают в DER — конвертировать, если openssl не читает как PEM
for f in root sub; do
  openssl x509 -in $f.cer -noout -text >/dev/null 2>&1 \
    && cp $f.cer $f.pem || openssl x509 -inform DER -in $f.cer -out $f.pem
done
/etc/ssl/russian-trusted/rebuild.sh   # склейка бандла, см. ниже
```

`rebuild.sh` собирает `ca-bundle.pem` = системные публичные CA + два
сертификата Минцифры. **Склеивать только с переводом строки между файлами**
(`for f in ...; do cat "$f"; echo; done`): у скачанных `.cer` нет `\n` в
конце, при простом `cat` первый `BEGIN CERTIFICATE` слипается с предыдущим
`END CERTIFICATE`, и весь бандл становится нечитаемым (`curl: (77) error
setting certificate file`).

В `backend/.env`: `CA_BUNDLE=/etc/ssl/russian-trusted/ca-bundle.pem`.

Проверка:

```bash
echo | openssl s_client -connect securepay.tinkoff.ru:443 \
  -servername securepay.tinkoff.ru -CAfile /etc/ssl/russian-trusted/ca-bundle.pem \
  2>/dev/null | grep "Verify return code"     # ожидается 0 (ok)
```

Бандл нужно пересобрать (`rebuild.sh`) после обновления пакета
`ca-certificates` — иначе список публичных CA в нём устареет.

## Т-Банк

1. В ЛК Интернет-эквайринга клиента создать терминал, взять TerminalKey/Password.
2. URL нотификаций: `https://ДОМЕН/api/payments/webhook`.
3. Флоу уже безопасный: цены пересчитываются на сервере из каталога
   (клиент не может оплатить 1 ₽), CRM-заказ создаётся **только после
   CONFIRMED** и сверки суммы в копейках; повторные вебхуки идемпотентны.
4. Чек 54-ФЗ формируется в Init (`Receipt`, УСН доход-расход, «Букет цветов») —
   если у терминала клиента подключена облачная фискализация, онлайн-платежи
   фискализирует сам Т-Банк. Уточнить режим при подключении.

## AQSI

Смарт-терминал aQsi 5Ф — это офлайн-касса магазина. В CRM уже есть:
- `services/aqsi.py` + `fiscal_models.py` — чеки POS-продаж через API aQsi
  (`https://api.aqsi.ru/pub`), тег 1055 = УСН доход, НДС не облагается;
- экран POS в админке пробивает чек при закрытии продажи, когда заданы
  `AQSI_API_KEY`/`AQSI_DEVICE_ID`.
Достаточно получить у клиента API-ключ из ЛК aQsi и id устройства
(`GET /pub/v4/Devices`).

## Что уже проверено локально (SQLite, порт 8011)

- `alembic upgrade head` → 22 миграции, сид: 3 категории, 53 товара,
  77 SWV/цен, 77 фото; повторный запуск ничего не дублирует.
- `/api/recipes`, `/api/recipe-categories`, `/api/recipes/{id}` — отдают
  каталог из своей БД (JSON:API-формы прежние, витрина не менялась).
- Заказ с подделанной ценой 1 ₽ → сервер пересчитал в 2400 ₽.
- Вебхук CONFIRMED → `payment_status=paid`, создан CRM-заказ №1: букет с
  привязкой к рецепту, строка состава, клиент по телефону, история статусов.
- Товар «по запросу» (0 ₽) не даёт оформить онлайн (422), на витрине — CTA
  в WhatsApp/Telegram.

## Перед запуском (руками)

- [ ] Домен клиента + DNS на VPS, дождаться сертификата Caddy.
- [ ] Реквизиты ИП клиента в `/offer` и `/privacy` — сейчас там плейсхолдеры
      `[реквизиты ИП — заполнить]`.
- [ ] Боевые ключи Т-Банк (после модерации магазина) и тестовый платёж 10 ₽.
- [ ] Ключи aQsi, тестовый чек с POS-экрана.
- [ ] Пересидить каталог с боевым `--assets-base-url https://ДОМЕН/products`.
- [ ] Логин/пароль админки владельцу; краткий инструктаж по /admin.
- [ ] Яндекс-метрика/вебмастер, если клиент захочет (на таплинке была
      метрика 99822358 — счётчик принадлежит клиенту).
