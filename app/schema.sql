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
ALTER TABLE ad_tickets ADD COLUMN IF NOT EXISTS ip_hash TEXT;   -- keyed hash of the address, kept 8 days
ALTER TABLE ad_tickets ADD COLUMN IF NOT EXISTS secs REAL;      -- server-measured time from ticket to reward
CREATE INDEX IF NOT EXISTS ad_tickets_ip ON ad_tickets(ip_hash, completed_at) WHERE ip_hash IS NOT NULL;

-- Accounts whose rewards look scripted: rewards stop until paused_until (an admin can clear it sooner).
CREATE TABLE IF NOT EXISTS ad_flags (
  user_id      BIGINT PRIMARY KEY,
  reason       TEXT NOT NULL,
  detail       TEXT,
  flagged_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
  paused_until TIMESTAMPTZ NOT NULL,
  cleared_by   BIGINT
);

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
-- 2026-12: «خارطتي» can change at most twice per 30 days (app/mainchart.py); rows kept 60 days
CREATE TABLE IF NOT EXISTS main_changes (
  id         BIGSERIAL PRIMARY KEY,
  user_id    BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  profile_id BIGINT,
  counted    BOOLEAN NOT NULL DEFAULT TRUE,
  at         TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS main_changes_user ON main_changes(user_id, at);
-- Backfill a missing "My chart", except for users who just used up their changes (no free reset on reboot)
UPDATE profiles SET is_main=TRUE WHERE id IN (
  SELECT min(id) FROM profiles GROUP BY user_id HAVING NOT bool_or(is_main))
  AND user_id NOT IN (SELECT user_id FROM main_changes WHERE at > now() - interval '30 days');

-- 2026-12: relocated charts (astrocartography): at most 15 different cities per 30 days (app/places.py);
-- one row per city the first time it is opened in the window; rows kept 60 days
CREATE TABLE IF NOT EXISTS relocations (
  id       BIGSERIAL PRIMARY KEY,
  user_id  BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  cc       TEXT NOT NULL,
  city_id  BIGINT NOT NULL,
  at       TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS relocations_user ON relocations(user_id, at);

-- English forecast files live in their own tables (same shape as the Arabic ones)
CREATE TABLE IF NOT EXISTS content_daily_en (LIKE content_daily INCLUDING ALL);
CREATE TABLE IF NOT EXISTS content_weekly_en (LIKE content_weekly INCLUDING ALL);
CREATE TABLE IF NOT EXISTS content_daily_ru (LIKE content_daily INCLUDING ALL);
CREATE TABLE IF NOT EXISTS content_daily_kk (LIKE content_daily INCLUDING ALL);
CREATE TABLE IF NOT EXISTS content_weekly_ru (LIKE content_weekly INCLUDING ALL);
CREATE TABLE IF NOT EXISTS content_weekly_kk (LIKE content_weekly INCLUDING ALL);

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



-- 2026-12: «احجز قراءة شخصية معنا»: user ↔ owner chat relayed by the bot (app/bot/booking.py).
-- Only routing is stored (who is chatting, which copied message belongs to whom), never message text.
CREATE TABLE IF NOT EXISTS booking_chats (
  user_id   BIGINT PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
  topic     TEXT,
  opened_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  last_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS booking_msgs (
  admin_chat BIGINT NOT NULL,
  admin_msg  BIGINT NOT NULL,
  user_id    BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (admin_chat, admin_msg)
);

-- 2026-12-21: bookings in the admin dashboard. booking_requests = one row per person who ever asked for a
-- reading (kept after the chat closes, until the owner deletes it); booking_inbox = the messages both ways,
-- text or caption plus Telegram's file id for media (the file itself stays on Telegram's servers).
-- Deleted by the owner from the dashboard, with /deletemydata, or after 12 months (docs/PRIVACY.md).
CREATE TABLE IF NOT EXISTS booking_requests (
  user_id   BIGINT PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
  topic     TEXT,
  first_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
  last_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
  seen_at   TIMESTAMPTZ
);
CREATE TABLE IF NOT EXISTS booking_inbox (
  id         BIGSERIAL PRIMARY KEY,
  user_id    BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  dir        TEXT NOT NULL,                  -- in (from the user) | out (our reply)
  kind       TEXT NOT NULL,                  -- text | photo | voice | video | document | audio | sticker | video_note | request | other
  body       TEXT,
  file_id    TEXT,
  file_name  TEXT,
  src_chat   BIGINT,                         -- where the original sits (to copy it to the admin's Telegram)
  src_msg    BIGINT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS booking_inbox_user ON booking_inbox(user_id, created_at);
CREATE UNIQUE INDEX IF NOT EXISTS booking_inbox_src ON booking_inbox(src_chat, src_msg) WHERE src_msg IS NOT NULL;
-- Earlier requests (before messages were kept): one row per person, once. Their old messages can be pulled
-- in later from the dashboard (app/bot/booking.py import_old), from the copies in the admin's chat.
INSERT INTO booking_requests(user_id, topic, first_at, last_at)
  SELECT m.user_id, c.topic, min(m.created_at), max(m.created_at)
  FROM booking_msgs m JOIN users u ON u.id = m.user_id LEFT JOIN booking_chats c ON c.user_id = m.user_id
  WHERE NOT EXISTS (SELECT 1 FROM kv WHERE key = 'booking_inbox_since')
  GROUP BY m.user_id, c.topic
  ON CONFLICT (user_id) DO NOTHING;
INSERT INTO booking_requests(user_id, topic, first_at, last_at)
  SELECT c.user_id, c.topic, c.opened_at, c.last_at FROM booking_chats c
  WHERE NOT EXISTS (SELECT 1 FROM kv WHERE key = 'booking_inbox_since')
  ON CONFLICT (user_id) DO NOTHING;
INSERT INTO kv(key, value) VALUES ('booking_inbox_since', now()::text) ON CONFLICT (key) DO NOTHING;

-- 2026-12-21: suggestions the owner has answered (from the dashboard, /reply, or marked by hand)
ALTER TABLE feedback ADD COLUMN IF NOT EXISTS replied_at TIMESTAMPTZ;
ALTER TABLE feedback ADD COLUMN IF NOT EXISTS reply TEXT;

-- 2026-12-21: per-user activity per day for the dashboard (app/activity.py). Estimates only: sessions and
-- seconds come from the times of the person's own actions; daily_opens = taps on «Open the app» under that
-- day's horoscope message. Kept 180 days.
CREATE TABLE IF NOT EXISTS user_days (
  user_id     BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  day         DATE NOT NULL,
  sessions    INT NOT NULL DEFAULT 0,
  seconds     INT NOT NULL DEFAULT 0,
  app_actions INT NOT NULL DEFAULT 0,
  bot_actions INT NOT NULL DEFAULT 0,
  daily_sent  BOOLEAN NOT NULL DEFAULT FALSE,
  daily_opens INT NOT NULL DEFAULT 0,
  PRIMARY KEY (user_id, day)
);
CREATE INDEX IF NOT EXISTS user_days_day ON user_days(day);

-- Weekly personal forecast (transits + dashas): sent on the birth weekday. natal caches the natal points
-- of «خارطتي» (natal_key says which version of the chart); enabled = the user's own on/off.
CREATE TABLE IF NOT EXISTS weekly_transits (
  user_id    BIGINT PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
  enabled    BOOLEAN NOT NULL DEFAULT TRUE,
  last_sent  DATE,
  natal      JSONB,
  natal_key  TEXT
);
CREATE TABLE IF NOT EXISTS transit_reports (
  user_id    BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  week_start DATE NOT NULL,
  data       JSONB NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (user_id, week_start)
);

-- Country they live in now: optional, asked once in the app, the user can change or clear it any time.
-- Two-letter ISO code only (no city, no coordinates). Goes with the users row on /deletemydata.
ALTER TABLE users ADD COLUMN IF NOT EXISTS country TEXT;
ALTER TABLE users ADD COLUMN IF NOT EXISTS country_asked BOOLEAN NOT NULL DEFAULT FALSE;

-- Russian-language users confirm they are not citizens of the Russian Federation (152-FZ data localisation)
ALTER TABLE users ADD COLUMN IF NOT EXISTS ru_ack_at TIMESTAMPTZ;
-- Last "would you like to support the bot?" reminder: at most one every 15 days
ALTER TABLE users ADD COLUMN IF NOT EXISTS donate_nudged_at TIMESTAMPTZ;
ALTER TABLE users ADD COLUMN IF NOT EXISTS ru_declined_at TIMESTAMPTZ;

-- First-run tour (app/bot/tour.py). onboard_pending is TRUE only on rows inserted from now on (db.upsert_user),
-- so people who were already here never get the tour; tour_at = when it started; the guide PDF goes once.
ALTER TABLE users ADD COLUMN IF NOT EXISTS onboard_pending BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE users ADD COLUMN IF NOT EXISTS tour_at TIMESTAMPTZ;
ALTER TABLE users ADD COLUMN IF NOT EXISTS guide_sent_at TIMESTAMPTZ;
CREATE INDEX IF NOT EXISTS users_tour_pending ON users(tour_at) WHERE guide_sent_at IS NULL AND tour_at IS NOT NULL;

-- 2026-12 sales: a personal monthly price for a few days after the free month ends (app/sales.py).
-- Star subscriptions renew at the price they were bought at, so whoever subscribes in the window keeps it.
CREATE TABLE IF NOT EXISTS offers (
  user_id    BIGINT PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
  kind       TEXT NOT NULL,                 -- comeback
  stars      INT NOT NULL,
  ends_at    TIMESTAMPTZ NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 2026-12: "want your daily horoscope?" every 5-6 days to people who are not subscribed (app/dailynudge.py)
ALTER TABLE users ADD COLUMN IF NOT EXISTS daily_nudged_at TIMESTAMPTZ;
ALTER TABLE users ADD COLUMN IF NOT EXISTS daily_nudges INT NOT NULL DEFAULT 0;
ALTER TABLE users ADD COLUMN IF NOT EXISTS daily_nudge_off BOOLEAN NOT NULL DEFAULT FALSE;

-- 2026-12: the daily card (app/card.py). Telegram's own copy of a picture, so it is uploaded once. Nothing personal.
CREATE TABLE IF NOT EXISTS card_files (
  sig     TEXT NOT NULL,
  shape   TEXT NOT NULL,
  day     DATE NOT NULL,
  file_id TEXT NOT NULL,
  PRIMARY KEY (sig, shape)
);
