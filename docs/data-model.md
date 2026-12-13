# Модель данных: «Поездка вместе»

> Строится из словаря `docs/vision.md`: каждая сущность словаря — здесь; каждое поле нужно
> хотя бы одному ФТ. Логическая модель → физическая (PostgreSQL). Деньги — целые минорные
> единицы (копейки), `BIGINT`; дробных сумм нет.

## 1. Логическая модель

```mermaid
erDiagram
  USER ||--o{ TRIP_MEMBER : "участвует"
  USER ||--o{ TRIP : "владеет"
  TRIP ||--|{ TRIP_MEMBER : "состав"
  TRIP ||--o{ INVITATION : "приглашения"
  TRIP ||--|{ DAY : "дни"
  DAY ||--o{ ACTIVITY : "активности"
  TRIP ||--o{ EXPENSE : "расходы"
  TRIP ||--o{ CATEGORY_LIMIT : "лимиты"
  CATEGORY ||--o{ ACTIVITY : "категория"
  CATEGORY ||--o{ EXPENSE : "категория"
  CATEGORY ||--o{ CATEGORY_LIMIT : "лимит"
  EXPENSE ||--|{ EXPENSE_SHARE : "доли"
  TRIP_MEMBER ||--o{ EXPENSE_SHARE : "доля"

  USER {
    uuid id PK
    text email UK "OQ-1: способ входа не выбран"
    text password_hash "OQ-1"
    text name "отображаемое имя, ФТ-26; добавляется в срезе С-2"
    timestamptz created_at
  }
  TRIP {
    uuid id PK
    text title "ФТ-1"
    text destination "ФТ-1, направление — текст"
    date start_date "ФТ-1, ФТ-2"
    date end_date "ФТ-1, ФТ-2"
    char3 currency "ФТ-1, БП-3"
    uuid owner_id FK "ФТ-1, БП-1"
    bigint budget_minor "ФТ-18, ФТ-24"
    timestamptz created_at
    timestamptz updated_at "ФТ-34"
    int version "ФТ-34"
  }
  TRIP_MEMBER {
    uuid id PK "порядок joined_at для остатка"
    uuid trip_id FK
    uuid user_id FK
    text role "owner | member, БП-1"
    timestamptz joined_at "ФТ-20, ФТ-27"
  }
  INVITATION {
    uuid id PK
    uuid trip_id FK
    text token_hash UK "ФТ-3, НФТ-10: хранится хеш"
    text status "active | revoked | expired, БП-8"
    timestamptz created_at "ФТ-3"
    timestamptz expires_at "created_at + 7 дней, БП-8"
    timestamptz revoked_at "ФТ-4"
  }
  DAY {
    uuid id PK
    uuid trip_id FK
    date date "ФТ-2"
  }
  ACTIVITY {
    uuid id PK
    uuid day_id FK
    uuid author_id FK "ФТ-35: менять может автор"
    text title "ФТ-15"
    time time_optional "ФТ-15, может быть пустым"
    text place "ФТ-15, место — текст"
    bigint planned_cost_minor "ФТ-15, ФТ-17"
    text category_code FK "ФТ-15"
    int position "ФТ-16"
    timestamptz created_at
    timestamptz updated_at "ФТ-34"
  }
  CATEGORY {
    text code PK "food | lodging | transport | excursions | other"
    text title "справочник MVP"
  }
  CATEGORY_LIMIT {
    uuid trip_id FK
    text category_code FK
    bigint limit_minor "ФТ-18"
  }
  EXPENSE {
    uuid id PK
    uuid trip_id FK
    bigint amount_minor "ФТ-19, > 0"
    uuid payer_id FK "ФТ-19, ФТ-21"
    text category_code FK "ФТ-19"
    uuid day_id FK "ФТ-19, день в диапазоне"
    uuid author_id FK "изменяет и удаляет автор"
    timestamptz created_at
    timestamptz updated_at "ФТ-34"
    int version "ФТ-34"
  }
  EXPENSE_SHARE {
    uuid expense_id FK
    uuid member_id FK "участник деления"
    bigint share_minor "ФТ-20: q или q+1"
  }
```

### Сущности словаря

| Сущность (`vision.md`) | Хранится? | Где / почему |
|---|---|---|
| Поездка | да | `TRIP` |
| Направление | да, поле | `TRIP.destination` — текст, без координат |
| Владелец | да, роль | `TRIP.owner_id` + `TRIP_MEMBER.role = owner` (БП-1) |
| Участник | да | `TRIP_MEMBER` |
| Посторонний | **нет** | не участник; доступ проверяется по `TRIP_MEMBER` (ФТ-32) |
| Приглашение | да | `INVITATION`, хранится хеш токена |
| Маршрут | **нет отдельной таблицы** | последовательность `DAY` поездки |
| День | да | `DAY` |
| Активность | да | `ACTIVITY` |
| Место | да, поле | `ACTIVITY.place` — текст |
| Порядок | да, поле | `ACTIVITY.position` |
| Категория | да, справочник | `CATEGORY` |
| Бюджет | да, поле | `TRIP.budget_minor` |
| Лимит | да | `CATEGORY_LIMIT` |
| Расход | да | `EXPENSE` |
| Плательщик | да, FK | `EXPENSE.payer_id` |
| Доля | да | `EXPENSE_SHARE` |
| Баланс | **нет, вычисляется** | `SUM(оплачено) − SUM(долей)` (ФТ-26) |
| Подсказка | **нет, вычисляется** | жадное сворачивание балансов (ФТ-27) |
| Сводка | **нет, вычисляется** | `B − F`, `L_c − F_c`, план дня (ФТ-24) |
| Валюта | да, поле | `TRIP.currency`, одна на поездку (БП-3) |
| Минорная единица | **соглашение** | все суммы — целые `BIGINT` в минорных единицах |

## 2. Физическая модель (PostgreSQL 16)

```sql
CREATE TABLE users (
  id uuid PRIMARY KEY,
  email text NOT NULL UNIQUE,
  password_hash text NOT NULL,
  name text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE trips (
  id uuid PRIMARY KEY,
  title text NOT NULL CHECK (length(btrim(title)) > 0),
  destination text NOT NULL,
  start_date date NOT NULL,
  end_date date NOT NULL CHECK (end_date >= start_date),
  currency char(3) NOT NULL,
  owner_id uuid NOT NULL REFERENCES users(id),
  budget_minor bigint CHECK (budget_minor >= 0),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  version int NOT NULL DEFAULT 1
);

CREATE TABLE trip_members (
  id uuid PRIMARY KEY,
  trip_id uuid NOT NULL REFERENCES trips(id),
  user_id uuid NOT NULL REFERENCES users(id),
  role text NOT NULL CHECK (role IN ('owner','member')),
  joined_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (trip_id, user_id)
);
CREATE UNIQUE INDEX one_owner_per_trip ON trip_members (trip_id) WHERE role = 'owner';

CREATE TABLE invitations (
  id uuid PRIMARY KEY,
  trip_id uuid NOT NULL REFERENCES trips(id),
  token_hash text NOT NULL UNIQUE,
  status text NOT NULL CHECK (status IN ('active','revoked','expired')),
  created_at timestamptz NOT NULL DEFAULT now(),
  expires_at timestamptz NOT NULL,
  revoked_at timestamptz,
  CHECK (expires_at > created_at)
);
CREATE UNIQUE INDEX one_active_invitation ON invitations (trip_id) WHERE status = 'active';

CREATE TABLE days (
  id uuid PRIMARY KEY,
  trip_id uuid NOT NULL REFERENCES trips(id),
  date date NOT NULL,
  UNIQUE (trip_id, date)
);

CREATE TABLE categories (
  code text PRIMARY KEY,
  title text NOT NULL
);

CREATE TABLE activities (
  id uuid PRIMARY KEY,
  day_id uuid NOT NULL REFERENCES days(id),
  author_id uuid NOT NULL REFERENCES users(id),
  title text NOT NULL CHECK (length(btrim(title)) > 0),
  time_optional time,
  place text,
  planned_cost_minor bigint NOT NULL DEFAULT 0 CHECK (planned_cost_minor >= 0),
  category_code text NOT NULL REFERENCES categories(code),
  position int NOT NULL CHECK (position >= 0),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (day_id, position) DEFERRABLE INITIALLY DEFERRED
);

CREATE TABLE category_limits (
  trip_id uuid NOT NULL REFERENCES trips(id),
  category_code text NOT NULL REFERENCES categories(code),
  limit_minor bigint NOT NULL CHECK (limit_minor >= 0),
  PRIMARY KEY (trip_id, category_code)
);

CREATE TABLE expenses (
  id uuid PRIMARY KEY,
  trip_id uuid NOT NULL REFERENCES trips(id),
  amount_minor bigint NOT NULL CHECK (amount_minor > 0),
  payer_id uuid NOT NULL REFERENCES trip_members(id),
  category_code text NOT NULL REFERENCES categories(code),
  day_id uuid NOT NULL REFERENCES days(id),
  author_id uuid NOT NULL REFERENCES users(id),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  version int NOT NULL DEFAULT 1
);

CREATE TABLE expense_shares (
  expense_id uuid NOT NULL REFERENCES expenses(id) ON DELETE CASCADE,
  member_id uuid NOT NULL REFERENCES trip_members(id),
  share_minor bigint NOT NULL CHECK (share_minor >= 0),
  PRIMARY KEY (expense_id, member_id)
);

CREATE INDEX trips_owner ON trips (owner_id);
CREATE INDEX members_user ON trip_members (user_id);
CREATE INDEX activities_day ON activities (day_id, position);
CREATE INDEX expenses_trip_day ON expenses (trip_id, day_id);
CREATE INDEX shares_member ON expense_shares (member_id);
```

## 3. Правила целостности и расчётов

| Правило | Где обеспечивается |
|---|---|
| Владелец один и всегда есть (БП-1) | `one_owner_per_trip` + запрет выхода владельца в домене (ФТ-29) |
| Лимит 8 участников (ФТ-6, НФТ-12) | проверка в транзакции принятия приглашения; API → 422 |
| Одна активная ссылка (БП-8) | частичный уникальный индекс `one_active_invitation` |
| Токен ≥ 128 бит, TTL 7 дней (НФТ-10) | генерация в домене; `expires_at = created_at + interval '7 days'` |
| Сумма долей = сумме расхода (БП-4) | транзакция: `SUM(share_minor) = amount_minor`; проверка в домене до коммита |
| Остаток деления детерминирован (ФТ-20) | домен: `q = S div n`, первые `r` — по `joined_at`, затем `id` |
| Баланс (ФТ-26) | запрос: `SUM(paid) − SUM(shares)` |
| Подсказка (ФТ-27) | домен: сортировка по net-балансу, при равенстве — `joined_at`, затем `id` |
| Last write wins (ФТ-34) | `updated_at`/`version`: применяется запись с большим `updated_at`, при равенстве — с большим `id` сохранения |
| День расхода в диапазоне (ФТ-19) | проверка `day.trip_id = expense.trip_id` + `day.date BETWEEN start_date AND end_date` |
| Удаление поездки/участника | не входит в MVP (ФТ-28, ФТ-33 Won’t) — каскадов нет |

## 4. Хранение и пересмотр

- СУБД: PostgreSQL 16 (managed), одна база, схема `public`. Почему: транзакции для деления и балансов, уникальные индексы для приглашений и владельца, знакомый SQL для агентов.
- Миграции: Alembic, только вперёд; миграция — отдельный коммит с тестом.
- Когда пересматриваем: если НФТ-2/НФТ-3 не проходят на 500 расходах и 8 участниках — добавить материализованные балансы или кэш; если появится несколько валют — вынести курс в отдельную сущность (сейчас «не входит»).
- Персональные данные: email и хеш пароля; в логи не пишем, в репозитории секретов нет.

## 5. Границы ДЗ 7: данные фичи «добавление расхода с равным делением»

Фича использует шесть доменных сущностей и `USER` только для идентификатора текущего пользователя; остальные таблицы в ДЗ 7 не создаются в тестовом контуре и не меняются. Контракт операции — [`api.md`](api.md) §2.2, проверки — [`testing.md`](testing.md) §12.

| Сущность | Поля, нужные фиче | Ограничения и роль |
|---|---|---|
| `USER` | `id` | только идентификатор текущего пользователя; вход и пароль — OQ-1, вне границ |
| `TRIP` | `id`, `start_date`, `end_date` | границы диапазона дня расхода (ФТ-19) |
| `TRIP_MEMBER` | `id`, `trip_id`, `user_id`, `role`, `joined_at` | участие в поездке и порядок остатка (ФТ-20); `UNIQUE (trip_id, user_id)` |
| `DAY` | `id`, `trip_id`, `date` | день расхода принадлежит той же поездке (ФТ-19); `UNIQUE (trip_id, date)` |
| `CATEGORY` | `code` | справочник категорий; пользовательских категорий нет |
| `EXPENSE` | `id`, `trip_id`, `amount_minor`, `payer_id`, `category_code`, `day_id`, `author_id`, `created_at` | `amount_minor > 0`; `payer_id` — участник этой поездки (ФТ-19, ФТ-21); `updated_at`/`version` заполняются значениями по умолчанию, last write wins не реализуется |
| `EXPENSE_SHARE` | `expense_id`, `member_id`, `share_minor` | `PRIMARY KEY (expense_id, member_id)`; `share_minor >= 0`; доли только участникам деления (ФТ-20) |

### 5.1. Инварианты фичи

- `SUM(EXPENSE_SHARE.share_minor) = EXPENSE.amount_minor` — проверяется в домене до коммита и гарантируется одной транзакцией (БП-4).
- `EXPENSE.payer_id` и все `EXPENSE_SHARE.member_id` ссылаются на `TRIP_MEMBER` той же поездки; чужие участники отклоняются как ошибка полей.
- `EXPENSE.day_id` ссылается на `DAY` с `trip_id = EXPENSE.trip_id`; `DAY.date` лежит в `TRIP.start_date..TRIP.end_date`.
- Плательщик вне `split_member_ids` допустим и не получает строку доли (ФТ-21).
- Остаток `r` назначается первым `r` участникам в порядке «плательщик, если в делении, затем `joined_at`, затем `id`» (ФТ-20).
- Повторная строка доли для одного участника невозможна из-за первичного ключа; дубли в запросе отклоняются валидацией.

### 5.2. Чего в ДЗ 7 нет

- `INVITATION`, `ACTIVITY`, `CATEGORY_LIMIT` не используются.
- Поля `TRIP.title`, `destination`, `currency`, `budget_minor`, `owner_id` не участвуют в расчёте фичи; владелец участвует как обычная запись `TRIP_MEMBER`.
- Балансы, подсказка и сводка не хранятся и в этой фиче не считаются (ФТ-24, ФТ-26, ФТ-27 — вне границ).
- Каскадное удаление и миграции не выполняются: схема тестового контура создаётся из моделей SQLAlchemy (`architecture.md` §7).
- Идентификаторы в тестовом контуре — строки (`anya`, `boris`); UUID-формат из физической модели в ДЗ 7 не проверяется. При развёртывании тип приводится к `uuid`.

## 6. Границы ДЗ 8: срезы С-2 и С-3

Срез С-2 «Балансы и подсказка» только читает данные; срез С-3 «Изменение и удаление расхода»
меняет существующие строки. Контракты операций — [`api.md`](api.md) §2.3, §2.4, §2.7, §2.8;
проверки — [`testing.md`](testing.md) §13; задания — [`T-002`](../tasks/T-002.md) и
[`T-003`](../tasks/T-003.md).

| Сущность | Поля, нужные срезам | Ограничения и роль |
|---|---|---|
| `USER` | `id`, `name` | `name` — отображаемое имя в ответе балансов (`api.md` §2.3); поле добавляется в С-2 и заполняется фикстурами |
| `TRIP` | `id`, `start_date`, `end_date` | границы дней и проверка участия; остальные поля не используются |
| `TRIP_MEMBER` | `id`, `trip_id`, `user_id`, `role`, `joined_at` | состав поездки, права владельца и порядок остатка/подсказки |
| `EXPENSE` | `id`, `trip_id`, `amount_minor`, `payer_id`, `category_code`, `day_id`, `author_id`, `created_at`, `updated_at`, `version` | С-3 обновляет поля и увеличивает `version`; `updated_at`/`version` нужны для ФТ-34 |
| `EXPENSE_SHARE` | `expense_id`, `member_id`, `share_minor` | С-3 заменяет строки в одной транзакции; при удалении расходы и доли удаляются явно |
| `DAY`, `CATEGORY` | `id`, `trip_id`, `date`; `code` | проверки дня и категории при `PATCH` |

### 6.1. Инварианты срезов

- Баланс: `SUM(EXPENSE.amount_minor)` по плательщику минус `SUM(EXPENSE_SHARE.share_minor)` по
  участнику; сумма балансов поездки равна 0.
- Подсказка: жадное сворачивание net-балансов; должники — по возрастанию баланса, кредиторы — по
  убыванию, при равенстве — по `joined_at`, затем `id`; сумма переводов равна сумме положительных
  балансов.
- После `PATCH` сумма долей равна `EXPENSE.amount_minor`; старые строки долей удалены, новые
  записаны в той же транзакции (БП-4, ADR-002).
- После `DELETE` не остаётся ни расхода, ни его долей; повторное удаление даёт 404.
- Last write wins: `updated_at` — время сохранения; при равных временах побеждает больший
  `version`. `version` считается идентификатором сохранения, потому что отдельного ID у сохранения
  в модели нет.
- Балансы и подсказка не хранятся: таблиц под них нет, ответы считаются при чтении.

### 6.2. Чего в ДЗ 8 нет

- `INVITATION`, `ACTIVITY`, `CATEGORY_LIMIT` не используются.
- Создание поездки через API, бюджет, лимиты и сводка — срезы С-4 и С-8.
- Платежи и переводы не проводятся и не хранятся.
- Миграции и деплой не выполняются; схема тестов создаётся из моделей SQLAlchemy, тесты — SQLite
  in-memory (ADR-001).
- Идентификаторы в тестовом контуре остаются строками (`anya`, `boris`); UUID-формат проверяется
  при развёртывании.

## 7. Границы ДЗ 9: эпик С-4 «Создание поездки и дней»

Эпик использует четыре сущности: `USER` — только идентификатор текущего пользователя; `TRIP` —
создаётся с полным набором полей; `TRIP_MEMBER` — владелец; `DAY` — дни диапазона. Остальные
таблицы не создаются и не меняются. Контракты операций — [`api.md`](api.md) §2.1 и §2.9;
проверки — [`testing.md`](testing.md) §15; задания — [`T-004`](../tasks/T-004.md) и
[`T-005`](../tasks/T-005.md).

| Сущность | Поля, нужные эпику | Ограничения и роль |
|---|---|---|
| `USER` | `id`, `name` | только идентификатор и имя текущего пользователя; вход и пароль — OQ-1, вне границ |
| `TRIP` | `id`, `title`, `destination`, `start_date`, `end_date`, `currency`, `owner_id`, `created_at`, `updated_at`, `version` | `title`/`destination` непустые (проверка в домене), `end_date >= start_date`, `currency` — три буквы; `owner_id` указывает на пользователя-владельца; `updated_at`/`version` заполняются значениями по умолчанию (last write wins для `PATCH` — срез С-5) |
| `TRIP_MEMBER` | `id`, `trip_id`, `user_id`, `role`, `joined_at` | при создании поездки добавляется ровно одна запись `role = owner`; `UNIQUE (trip_id, user_id)`; `joined_at` задаёт порядок состава |
| `DAY` | `id`, `trip_id`, `date` | по одной строке на каждую дату `start_date..end_date` включительно; `UNIQUE (trip_id, date)` |

### 7.1. Инварианты эпика

- Владелец один и всегда есть: создаётся одна `TRIP_MEMBER` с `role = owner`; `TRIP.owner_id`
  указывает на её `user_id` (БП-1).
- `days_count = end_date − start_date + 1`; число строк `DAY` равно `days_count`, даты — без
  пропусков и дублей (ФТ-2).
- Поездка, владелец и дни пишутся в одной транзакции: при ошибке полей не сохраняется ничего.
- `GET /trips/{trip_id}` только читает; состав возвращается в порядке `joined_at`, затем `id`.
- Посторонний не получает ни строки данных: ответ `404` без названия, направления,
  `owner_member_id` и состава (ФТ-32).

### 7.2. Чего в ДЗ 9 нет

- `INVITATION`, `ACTIVITY`, `CATEGORY`, `CATEGORY_LIMIT`, `EXPENSE`, `EXPENSE_SHARE` не
  используются в эпике С-4.
- `PATCH`/`DELETE /trips` (срезы С-5 и Won’t-ФТ-33), приглашения (С-6), маршрут (С-7), бюджет (С-8)
  не реализуются.
- `GET /trips` (список поездок, ФТ-36) — гипотеза, не реализуется.
- Миграции и деплой не выполняются; схема тестов создаётся из моделей SQLAlchemy, тесты — SQLite
  in-memory (ADR-001).
- Идентификаторы в тестовом контуре — строки (`anya`, `trip_kazan`); UUID-формат проверяется при
  развёртывании.

## Проверка

- [x] Каждая сущность словаря `vision.md` есть в модели или помечена «не хранится, потому что…».
- [x] Каждое поле нужно хотя бы одному ФТ (ссылки в комментариях полей и в правилах).
- [x] Ключи и связи названы; ограничения бизнес-правил записаны (один владелец, одна активная ссылка, `> 0`, лимит 8).
