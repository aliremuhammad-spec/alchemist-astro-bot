-- Idempotent schema; applied on every boot.
CREATE TABLE IF NOT EXISTS users (
  id            BIGINT PRIMARY KEY,           -- Telegram user id
  first_name    TEXT,
  username      TEXT,
  lang          TEXT NOT NULL DEFAULT 'ar',
  tz            TEXT,                          -- current timezone (for daily delivery)
  start_param   TEXT,                          -- where they came from
  blocked       BOOLEAN NOT NULL DEFAULT FALSE,
  created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
  last_seen     TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS profiles (
  id          BIGSERIAL PRIMARY KEY,
  user_id     BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  name        TEXT NOT NULL,
  birth_date  DATE NOT NULL,
  birth_time  TIME,                            -- NULL = unknown
  city_id     BIGINT,
  city        TEXT,
  country     TEXT,
  lat         DOUBLE PRECISION NOT NULL,
  lng         DOUBLE PRECISION NOT NULL,
  tz          TEXT NOT NULL,
  indian_style TEXT NOT NULL DEFAULT 'north',
  is_main     BOOLEAN NOT NULL DEFAULT FALSE,
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS profiles_user ON profiles(user_id);

CREATE TABLE IF NOT EXISTS daily_prefs (
  user_id     BIGINT PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
  subscribed  BOOLEAN NOT NULL DEFAULT TRUE,
  send_time   TEXT NOT NULL DEFAULT '08:00',   -- HH:MM in tz
  tz          TEXT NOT NULL,
  sign        INT NOT NULL,                    -- 0..11
  last_sent   DATE
);

-- Channels and groups that receive the daily horoscope digest.
CREATE TABLE IF NOT EXISTS broadcast_chats (
  chat_id     BIGINT PRIMARY KEY,
  title       TEXT,
  kind        TEXT,                            -- channel | group | supergroup
  added_by    BIGINT,
  active      BOOLEAN NOT NULL DEFAULT TRUE,
  send_time   TEXT NOT NULL DEFAULT '09:00',
  tz          TEXT NOT NULL,
  lang        TEXT NOT NULL DEFAULT 'ar',
  last_sent   DATE,
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS content_daily (
  day        DATE PRIMARY KEY,
  data       JSONB NOT NULL,
  fetched_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS content_weekly (
  week_start DATE PRIMARY KEY,
  data       JSONB NOT NULL,
  fetched_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS feedback (
  id         BIGSERIAL PRIMARY KEY,
  user_id    BIGINT,
  text       TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS subscriptions (       -- premium (Stars or manual)
  id          BIGSERIAL PRIMARY KEY,
  user_id     BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  source      TEXT NOT NULL,                     -- stars | manual
  starts_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
  ends_at     TIMESTAMPTZ NOT NULL,
  charge_id   TEXT,
  granted_by  BIGINT,
  note        TEXT
);
CREATE INDEX IF NOT EXISTS subs_user ON subscriptions(user_id, ends_at);

CREATE TABLE IF NOT EXISTS ad_events (            -- ready for rewarded ads
  id         BIGSERIAL PRIMARY KEY,
  user_id    BIGINT,
  provider   TEXT NOT NULL,
  placement  TEXT NOT NULL,
  status     TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS events (               -- light analytics
  id         BIGSERIAL PRIMARY KEY,
  user_id    BIGINT,
  name       TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS kv (
  key   TEXT PRIMARY KEY,
  value TEXT NOT NULL
);

-- One-time tickets: an ad view (or a no-fill fallback) unlocks one synastry.
CREATE TABLE IF NOT EXISTS ad_tickets (
  id          TEXT PRIMARY KEY,
  user_id     BIGINT NOT NULL,
  placement   TEXT NOT NULL,
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
  completed_at TIMESTAMPTZ,
  provider    TEXT,
  used_at     TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS ad_tickets_user ON ad_tickets(user_id, created_at);

CREATE TABLE IF NOT EXISTS payments (
  id           BIGSERIAL PRIMARY KEY,
  user_id      BIGINT NOT NULL,
  stars        INT NOT NULL,
  charge_id    TEXT UNIQUE,
  payload      TEXT,
  recurring    BOOLEAN,
  first_recurring BOOLEAN,
  expires_at   TIMESTAMPTZ,
  refunded     BOOLEAN NOT NULL DEFAULT FALSE,
  created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- referrals (personal invites) and per-user credits
ALTER TABLE users ADD COLUMN IF NOT EXISTS report_credits INT NOT NULL DEFAULT 0;      -- free natal reports (invite gift)
ALTER TABLE users ADD COLUMN IF NOT EXISTS syn_report_credits INT NOT NULL DEFAULT 0;  -- paid synastry reports
CREATE TABLE IF NOT EXISTS referrals (
  invitee_id    BIGINT PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
  inviter_id    BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
  activated_at  TIMESTAMPTZ,
  reward_days   INT NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS referrals_inviter ON referrals(inviter_id);
CREATE TABLE IF NOT EXISTS report_log (
  id         BIGSERIAL PRIMARY KEY,
  user_id    BIGINT NOT NULL,
  kind       TEXT NOT NULL,                  -- natal | synastry
  paid_with  TEXT NOT NULL,                  -- premium | credit | admin
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS report_log_user ON report_log(user_id, kind, created_at);
ALTER TABLE broadcast_chats ADD COLUMN IF NOT EXISTS ref_link TEXT;                  -- owner's Telegram affiliate link

-- founding members + one-off notices
CREATE TABLE IF NOT EXISTS founders (
  user_id    BIGINT PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
  number     INT NOT NULL UNIQUE,
  claimed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS notices (
  user_id BIGINT NOT NULL, kind TEXT NOT NULL, ref TEXT NOT NULL, sent_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (user_id, kind, ref)
);

-- "My chart": the one profile that personal features (daily sign, transits, personal forecasts) follow
ALTER TABLE daily_prefs ADD COLUMN IF NOT EXISTS follow_main BOOLEAN NOT NULL DEFAULT FALSE;
CREATE UNIQUE INDEX IF NOT EXISTS profiles_one_main ON profiles(user_id) WHERE is_main;
UPDATE profiles SET is_main=TRUE WHERE id IN (
  SELECT min(id) FROM profiles GROUP BY user_id HAVING NOT bool_or(is_main));

-- English forecast files live in their own tables (same shape as the Arabic ones)
CREATE TABLE IF NOT EXISTS content_daily_en (LIKE content_daily INCLUDING ALL);
CREATE TABLE IF NOT EXISTS content_weekly_en (LIKE content_weekly INCLUDING ALL);

-- "delete my data": salted hash of erased ids (blocks re-claiming one-time gifts), founder slot kept used
CREATE TABLE IF NOT EXISTS erased (
  id_hash    TEXT PRIMARY KEY,
  founder_no INT,
  erased_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- inline mode: which result was picked (result_id only, never the query text)
ALTER TABLE events ADD COLUMN IF NOT EXISTS meta TEXT;

-- monthly forecasts (one row per month and language)
CREATE TABLE IF NOT EXISTS content_monthly (
  month      TEXT NOT NULL,          -- 'YYYY-MM'
  lang       TEXT NOT NULL,
  data       JSONB NOT NULL,
  fetched_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (month, lang)
);

-- 2026-12: one subscription row per Telegram charge (duplicate updates can't add days twice)
DELETE FROM subscriptions a USING subscriptions b
  WHERE a.charge_id IS NOT NULL AND a.charge_id = b.charge_id AND a.id > b.id;
CREATE UNIQUE INDEX IF NOT EXISTS subs_charge_uniq ON subscriptions(charge_id) WHERE charge_id IS NOT NULL;

-- 2026-12: events stay fast as they grow; rows older than 90 days are rolled up into daily counts
CREATE INDEX IF NOT EXISTS events_name_time ON events(name, created_at);
CREATE INDEX IF NOT EXISTS events_user ON events(user_id);
CREATE INDEX IF NOT EXISTS ad_events_time ON ad_events(created_at);
CREATE INDEX IF NOT EXISTS payments_user ON payments(user_id, created_at);
CREATE INDEX IF NOT EXISTS users_created ON users(created_at);
CREATE TABLE IF NOT EXISTS events_daily (
  day  DATE NOT NULL,
  name TEXT NOT NULL,
  n    INT  NOT NULL,
  PRIMARY KEY (day, name)
);

-- 2026-12: long sends (announcements, broadcasts) survive restarts and resume where they stopped
CREATE TABLE IF NOT EXISTS jobs (
  id           BIGSERIAL PRIMARY KEY,
  kind         TEXT NOT NULL,
  payload      JSONB NOT NULL DEFAULT '{}'::jsonb,
  cursor_id    BIGINT NOT NULL DEFAULT 0,
  ok           INT NOT NULL DEFAULT 0,
  fail         INT NOT NULL DEFAULT 0,
  status       TEXT NOT NULL DEFAULT 'running',
  report_to    BIGINT,
  locked_until TIMESTAMPTZ,
  created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 2026-12: «شوف توافقك مع حدا» (app/match.py)
CREATE TABLE IF NOT EXISTS match_invites (
  token      TEXT PRIMARY KEY,
  inviter    BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  profile_id BIGINT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
  kind       TEXT NOT NULL,
  is_group   BOOLEAN NOT NULL DEFAULT FALSE,
  chat_id    BIGINT,
  chat_title TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  expires_at TIMESTAMPTZ NOT NULL
);
CREATE INDEX IF NOT EXISTS match_invites_inviter ON match_invites(inviter);
CREATE TABLE IF NOT EXISTS matches (
  id         BIGSERIAL PRIMARY KEY,
  token      TEXT NOT NULL,
  kind       TEXT NOT NULL,
  a_uid      BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  a_profile  BIGINT REFERENCES profiles(id) ON DELETE SET NULL,
  b_uid      BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  b_profile  BIGINT REFERENCES profiles(id) ON DELETE SET NULL,
  chat_id    BIGINT,
  score      INT NOT NULL,
  data       JSONB NOT NULL DEFAULT '{}'::jsonb,
  report_at  TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (token, b_uid)
);
CREATE INDEX IF NOT EXISTS matches_a ON matches(a_uid);
CREATE INDEX IF NOT EXISTS matches_b ON matches(b_uid);

-- 2026-12: paid readings with astrologers (app/readings.py)
CREATE TABLE IF NOT EXISTS readers (
  id             BIGSERIAL PRIMARY KEY,
  user_id        BIGINT UNIQUE NOT NULL,              -- the astrologer's Telegram id
  status         TEXT NOT NULL DEFAULT 'draft',       -- draft | active | paused | hidden
  is_house       BOOLEAN NOT NULL DEFAULT FALSE,      -- the bot's own astrologer (no commission)
  card           JSONB NOT NULL DEFAULT '{}'::jsonb,  -- approved public card
  services       JSONB NOT NULL DEFAULT '[]'::jsonb,  -- approved services
  draft          JSONB,                               -- pending edits {card, services}
  draft_status   TEXT,                                -- pending | rejected
  draft_note     TEXT,
  photo          BYTEA,
  photo_draft    BYTEA,
  max_open       INT NOT NULL DEFAULT 10,             -- booking pauses at this many open orders
  commission_pct INT NOT NULL DEFAULT 25,
  review_left    INT NOT NULL DEFAULT 3,              -- deliveries the admin checks before release
  terms_at       TIMESTAMPTZ,                         -- accepted the partner agreement
  created_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS reading_orders (
  id             BIGSERIAL PRIMARY KEY,
  user_id        BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  reader_id      BIGINT NOT NULL REFERENCES readers(id),
  service        JSONB NOT NULL,                      -- snapshot of the service as bought
  profile        JSONB NOT NULL,                      -- snapshot of the birth data the reader may see
  question       TEXT,
  lang           TEXT NOT NULL DEFAULT 'ar',
  stars          INT NOT NULL,
  commission_pct INT NOT NULL,
  charge_id      TEXT UNIQUE,
  status         TEXT NOT NULL DEFAULT 'awaiting_payment', -- awaiting_payment|paid|review|delivered|refunded|cancelled
  due_at         TIMESTAMPTZ,
  delivered_at   TIMESTAMPTZ,
  payout         TEXT NOT NULL DEFAULT 'held',        -- held | paid
  payout_at      TIMESTAMPTZ,
  rating         INT,
  rating_note    TEXT,
  terms_version  TEXT,
  created_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS reading_orders_reader ON reading_orders(reader_id, status);
CREATE INDEX IF NOT EXISTS reading_orders_user ON reading_orders(user_id);
CREATE TABLE IF NOT EXISTS reading_parts (                 -- the delivery, kept as an archive
  id         BIGSERIAL PRIMARY KEY,
  order_id   BIGINT NOT NULL REFERENCES reading_orders(id) ON DELETE CASCADE,
  kind       TEXT NOT NULL,                                -- text | voice | audio | document | photo | video
  text       TEXT,
  file_id    TEXT,
  src_chat   BIGINT,
  src_msg    BIGINT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS reading_parts_order ON reading_parts(order_id);

-- 2026-12: partners' share is 75% (the bot keeps 25%, which covers the affiliate program's cut);
-- languages offered for now: Arabic and English
ALTER TABLE readers ALTER COLUMN commission_pct SET DEFAULT 25;
UPDATE readers SET commission_pct = 25 WHERE NOT is_house AND commission_pct = 20;
