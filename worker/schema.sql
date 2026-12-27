-- NestLonger form storage (Cloudflare D1)
--
-- Applied with:
--   npx wrangler d1 execute nestlonger-leads --remote --file worker/schema.sql
--
-- Note on PII: these tables hold a ZIP code plus free-text notes about an elderly
-- person's home. Treat them as sensitive. The submitter's IP is stored only as a
-- salted hash (ip_hash), enough to rate-limit without retaining the address itself.

CREATE TABLE IF NOT EXISTS leads (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  created_at  TEXT NOT NULL,
  source      TEXT,           -- entry point: homepage, grab-bars, adus, about, privacy, 404
  name        TEXT NOT NULL,
  email       TEXT NOT NULL,
  phone       TEXT,
  zip         TEXT NOT NULL,
  need        TEXT,           -- grab-bars | adu | home-safety | not-sure
  who         TEXT,           -- parent | both-parents | myself | other
  details     TEXT,
  ip_hash     TEXT,
  user_agent  TEXT
);

CREATE INDEX IF NOT EXISTS idx_leads_created ON leads (created_at);
CREATE INDEX IF NOT EXISTS idx_leads_source  ON leads (source);

CREATE TABLE IF NOT EXISTS partners (
  id                INTEGER PRIMARY KEY AUTOINCREMENT,
  created_at        TEXT NOT NULL,
  business          TEXT NOT NULL,
  contact           TEXT NOT NULL,
  email             TEXT NOT NULL,
  phone             TEXT,
  trade             TEXT,
  coverage          TEXT,
  license           TEXT,
  aging_experience  TEXT,
  ip_hash           TEXT,
  user_agent        TEXT
);

CREATE INDEX IF NOT EXISTS idx_partners_created ON partners (created_at);

CREATE TABLE IF NOT EXISTS subscribers (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  created_at  TEXT NOT NULL,
  email       TEXT NOT NULL UNIQUE,
  source      TEXT,
  ip_hash     TEXT
);

-- Per-IP submission log, used only for rate limiting. Rows older than the window
-- are pruned by the Worker on write, so this stays small.
CREATE TABLE IF NOT EXISTS rate_limit (
  ip_hash     TEXT NOT NULL,
  created_at  TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_rate_limit ON rate_limit (ip_hash, created_at);

-- ===== The onboarding flow at /start/ (added 2026-12-03) =====
-- Additive. On a database created before 2026-12-03, also run once:
--   ALTER TABLE leads ADD COLUMN profile_id INTEGER;
--   ALTER TABLE subscribers ADD COLUMN profile_id INTEGER;
--   ALTER TABLE profiles ADD COLUMN plan_email_pending INTEGER NOT NULL DEFAULT 0;
--   ALTER TABLE profiles ADD COLUMN plan_emailed_at TEXT;
-- Rollback: DROP TABLE profiles, case_briefs, accounts, sessions, content_gaps,
-- model_usage, model_calls, password_resets, email_sends; the two profile_id columns can stay (they are NULL).
--
-- PII: profiles hold a name, email, optional phone, ZIP and the family's answers,
-- including any "in my own words" text, which is also sent to the model provider.
-- Name, email and phone are never sent to the model.

CREATE TABLE IF NOT EXISTS profiles (
  id              INTEGER PRIMARY KEY AUTOINCREMENT,
  schema_version  INTEGER NOT NULL DEFAULT 1,
  created_at      TEXT NOT NULL,
  updated_at      TEXT NOT NULL,
  src             TEXT,
  who             TEXT,           -- mom | dad | both | self | other
  zip             TEXT,
  out_of_area     INTEGER NOT NULL DEFAULT 0,
  topic           TEXT,           -- house | money | care | paperwork | alone | fall | other
  topic_text      TEXT,
  intake          TEXT,           -- JSON: [{q, a}]
  answer          TEXT,           -- JSON: {summary, steps:[{title, text, href, rate}], out_of_area}
  path            TEXT,           -- help | plan
  name            TEXT,
  email           TEXT,
  phone           TEXT,
  claim_hash      TEXT,           -- one-time token that lets the submitter attach a password
  claim_expires   TEXT,
  plan_email_pending INTEGER NOT NULL DEFAULT 0,  -- 1 when the daily email cap deferred the plan email
  plan_emailed_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_profiles_email ON profiles (email);
CREATE INDEX IF NOT EXISTS idx_profiles_claim ON profiles (claim_hash);

CREATE TABLE IF NOT EXISTS case_briefs (
  id            INTEGER PRIMARY KEY AUTOINCREMENT,
  profile_id    INTEGER NOT NULL,
  created_at    TEXT NOT NULL,
  professional  TEXT,           -- contractor | home care agency | elder law attorney | care manager | other
  brief         TEXT,           -- JSON
  price_low     REAL,
  price_high    REAL,
  price_source  TEXT
);
CREATE INDEX IF NOT EXISTS idx_case_briefs_profile ON case_briefs (profile_id);

CREATE TABLE IF NOT EXISTS accounts (
  email          TEXT PRIMARY KEY,
  profile_id     INTEGER NOT NULL,
  password_hash  TEXT NOT NULL,   -- PBKDF2-SHA256, hex
  salt           TEXT NOT NULL,
  iterations     INTEGER NOT NULL,
  created_at     TEXT NOT NULL,
  last_login     TEXT
);

CREATE TABLE IF NOT EXISTS sessions (
  token_hash  TEXT PRIMARY KEY,   -- SHA-256 of the cookie token; the token itself is never stored
  email       TEXT NOT NULL,
  created_at  TEXT NOT NULL,
  expires_at  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_sessions_email ON sessions (email);

-- What families asked that no page answers. No family words: the topic and a short
-- description written by the model.
CREATE TABLE IF NOT EXISTS content_gaps (
  topic       TEXT NOT NULL,
  question    TEXT NOT NULL,
  count       INTEGER NOT NULL DEFAULT 1,
  first_seen  TEXT NOT NULL,
  last_seen   TEXT NOT NULL,
  PRIMARY KEY (topic, question)
);

-- Model spend by month, for the monthly ceiling.
CREATE TABLE IF NOT EXISTS model_usage (
  month          TEXT NOT NULL,   -- YYYY-MM
  model          TEXT NOT NULL,
  calls          INTEGER NOT NULL DEFAULT 0,
  input_tokens   INTEGER NOT NULL DEFAULT 0,
  output_tokens  INTEGER NOT NULL DEFAULT 0,
  cost_usd       REAL NOT NULL DEFAULT 0,
  PRIMARY KEY (month, model)
);

-- Per-IP model calls in the last hour, pruned on write.
CREATE TABLE IF NOT EXISTS model_calls (
  ip_hash     TEXT NOT NULL,
  created_at  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_model_calls ON model_calls (ip_hash, created_at);

-- One-time password reset links. The token is emailed; only its SHA-256 is stored.
CREATE TABLE IF NOT EXISTS password_resets (
  token_hash  TEXT PRIMARY KEY,
  email       TEXT NOT NULL,
  created_at  TEXT NOT NULL,
  expires_at  TEXT NOT NULL,
  used_at     TEXT
);
CREATE INDEX IF NOT EXISTS idx_password_resets_email ON password_resets (email);

-- Emails sent per UTC day, for the Resend free-plan cap.
CREATE TABLE IF NOT EXISTS email_sends (
  day    TEXT PRIMARY KEY,   -- YYYY-MM-DD
  count  INTEGER NOT NULL DEFAULT 0
);

-- Business self-listings (POST /api/partner). The Worker also creates this table on
-- first use. status: pending (license checked, waiting for the emailed link),
-- verified (link clicked; published by the nightly build), failed (a check failed;
-- never published). record_* are the state license record's fields as read at
-- record_read_at. token_hash is the SHA-256 of the confirmation link token.
CREATE TABLE IF NOT EXISTS listings (
  id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT NOT NULL, status TEXT NOT NULL,
  check_result TEXT, business TEXT NOT NULL, contact TEXT NOT NULL, trade TEXT, towns TEXT,
  phone TEXT, email TEXT NOT NULL, site_url TEXT, license_no TEXT,
  record_name TEXT, record_dba TEXT, record_type TEXT, record_status TEXT, record_expires TEXT,
  record_city TEXT, record_read_at TEXT, token_hash TEXT, confirmed_at TEXT,
  ip_hash TEXT, user_agent TEXT
);

-- Plan answers that fell back to the fixed answer (added 2026-12-13). The Worker also
-- creates this table on first use. No profile id and no family words: the topic, the
-- branch that gave up (check_code: not_allowed, no_pages, model, steps, rules, checker,
-- loop, or step_dropped when the plan was shown without the step that broke a rule)
-- and the Worker's own error text, cut to 200 characters with email and phone
-- shapes removed. Read by the site build into the records repo.
-- Rollback: DROP TABLE answer_fallbacks;
CREATE TABLE IF NOT EXISTS answer_fallbacks (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  topic       TEXT NOT NULL,
  check_code  TEXT NOT NULL,
  hit         TEXT,
  created_at  TEXT NOT NULL
);

-- Site searches (POST /api/search, added 2026-12-23). The Worker also creates this table
-- on first use. Nothing about who searched: no IP hash, no user agent, no time. A finished
-- search adds a row with opened = ''; opening a result adds one with the page's path. times
-- counts repeats on the same day. found: yes, close (nothing matched all the words), none.
-- Rollback: DROP TABLE searches;
CREATE TABLE IF NOT EXISTS searches (
  day    TEXT NOT NULL,
  words  TEXT NOT NULL,
  found  TEXT NOT NULL,
  opened TEXT NOT NULL DEFAULT '',
  times  INTEGER NOT NULL DEFAULT 1,
  PRIMARY KEY (day, words, found, opened)
);

-- Links a family makes to share a plan (added 2026-12-23). The Worker also creates this
-- table and the next on first use. token_hash and off_hash are SHA-256 of random tokens,
-- the first in the link and the second held by the family to turn it off. plan holds the
-- steps only. profile_id is empty until the family leaves an email. The daily run deletes
-- expired rows.
-- Rollback: DROP TABLE plan_shares;
CREATE TABLE IF NOT EXISTS plan_shares (
  token_hash TEXT PRIMARY KEY, off_hash TEXT NOT NULL, profile_id INTEGER, plan TEXT NOT NULL,
  created_at TEXT NOT NULL, expires_at TEXT NOT NULL
);

-- What happens with a plan after it is emailed (added 2026-12-23). done: the ticked steps,
-- counted from 1. checkins: 1 when they asked for the monthly email. next_send: when the
-- next one is due. sent: how many went out, six at most.
-- Rollback: DROP TABLE plan_followups;
CREATE TABLE IF NOT EXISTS plan_followups (
  profile_id INTEGER PRIMARY KEY, done TEXT NOT NULL DEFAULT '[]', checkins INTEGER NOT NULL DEFAULT 0,
  next_send TEXT, sent INTEGER NOT NULL DEFAULT 0, updated_at TEXT NOT NULL
);

-- The family page at /family/ (added 2026-12). The Worker also creates these tables on
-- first use. Only an emailed link, or the code beside it, opens a session; token_hash is the SHA-256 of a random
-- token. Links are deleted a day after they expire. Deleting a page removes every row that
-- carries its family_id, and the leads made from it.
-- Rollback: DROP TABLE families; and the same for each family_ table below.
CREATE TABLE IF NOT EXISTS families (
  id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, zip TEXT, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS family_members (
  id INTEGER PRIMARY KEY AUTOINCREMENT, family_id INTEGER NOT NULL, email TEXT NOT NULL, name TEXT NOT NULL,
  starter INTEGER NOT NULL DEFAULT 0, joined_at TEXT NOT NULL, UNIQUE (family_id, email));
CREATE INDEX IF NOT EXISTS idx_family_members_email ON family_members (email);
CREATE TABLE IF NOT EXISTS family_tasks (
  id INTEGER PRIMARY KEY AUTOINCREMENT, family_id INTEGER NOT NULL, title TEXT NOT NULL, detail TEXT, href TEXT, pro TEXT,
  phase TEXT NOT NULL, due TEXT, owner_id INTEGER, done_at TEXT, done_by INTEGER, created_at TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS idx_family_tasks ON family_tasks (family_id);
CREATE TABLE IF NOT EXISTS family_people (
  id INTEGER PRIMARY KEY AUTOINCREMENT, family_id INTEGER NOT NULL, role TEXT NOT NULL, name TEXT NOT NULL,
  phone TEXT, email TEXT, about TEXT, created_at TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS idx_family_people ON family_people (family_id);
CREATE TABLE IF NOT EXISTS family_notes (
  id INTEGER PRIMARY KEY AUTOINCREMENT, family_id INTEGER NOT NULL, member_id INTEGER NOT NULL, author TEXT NOT NULL,
  task_id INTEGER, body TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS idx_family_notes ON family_notes (family_id);
CREATE TABLE IF NOT EXISTS family_requests (
  id INTEGER PRIMARY KEY AUTOINCREMENT, family_id INTEGER NOT NULL, role TEXT NOT NULL, task_id INTEGER,
  profile_id INTEGER NOT NULL, asked_by TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS family_links (
  token_hash TEXT PRIMARY KEY, kind TEXT NOT NULL, email TEXT NOT NULL, family_id INTEGER, name TEXT,
  created_at TEXT NOT NULL, expires_at TEXT NOT NULL, used_at TEXT);
CREATE INDEX IF NOT EXISTS idx_family_links ON family_links (email, created_at);
CREATE TABLE IF NOT EXISTS family_sessions (
  token_hash TEXT PRIMARY KEY, email TEXT NOT NULL, created_at TEXT NOT NULL, expires_at TEXT NOT NULL);
-- Added 2026-12-26: to-dos that come back (only the last time is kept), who asked for
-- reminder emails and what each was told about, and when each person last opened the page.
CREATE TABLE IF NOT EXISTS family_repeats (
  task_id INTEGER PRIMARY KEY, family_id INTEGER NOT NULL, every TEXT NOT NULL, month_day INTEGER NOT NULL,
  last_done TEXT, last_by TEXT, times INTEGER NOT NULL DEFAULT 0, due_before TEXT);
CREATE TABLE IF NOT EXISTS family_reminders (
  member_id INTEGER PRIMARY KEY, family_id INTEGER NOT NULL, yes INTEGER NOT NULL, at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS family_told (
  id INTEGER PRIMARY KEY AUTOINCREMENT, family_id INTEGER NOT NULL, member_id INTEGER NOT NULL, task_id INTEGER NOT NULL,
  kind TEXT NOT NULL, due TEXT, given_at TEXT, sent_at TEXT);
CREATE INDEX IF NOT EXISTS idx_family_told ON family_told (task_id, member_id);
CREATE TABLE IF NOT EXISTS family_seen (
  member_id INTEGER PRIMARY KEY, family_id INTEGER NOT NULL, first_seen TEXT NOT NULL, last_seen TEXT NOT NULL, prev_seen TEXT);
CREATE TABLE IF NOT EXISTS family_added (
  kind TEXT NOT NULL, item_id INTEGER NOT NULL, family_id INTEGER NOT NULL, member_id INTEGER NOT NULL, PRIMARY KEY (kind, item_id));
-- Added 2026-12-26: the 6-digit code beside a sign-in link (code_hash is keyed with the
-- Worker's secret; rows go a day after the code runs out), and when a note was last changed.
CREATE TABLE IF NOT EXISTS family_codes (
  link_hash TEXT PRIMARY KEY, email TEXT NOT NULL, code_hash TEXT NOT NULL, expires_at TEXT NOT NULL,
  tries INTEGER NOT NULL DEFAULT 0, used_at TEXT);
CREATE INDEX IF NOT EXISTS idx_family_codes ON family_codes (email, expires_at);
CREATE TABLE IF NOT EXISTS family_note_changes (
  note_id INTEGER PRIMARY KEY, family_id INTEGER NOT NULL, at TEXT NOT NULL);
-- Added 2026-12-26: visits (day and times are kept as typed, at the home; a weekly one starts
-- on day and ends on until), the weeks one is skipped (moved: a visit of its own took its
-- place), and calendar addresses (key_hash is one-way). Old visits and skips go after 30 days.
CREATE TABLE IF NOT EXISTS family_visits (
  id INTEGER PRIMARY KEY AUTOINCREMENT, family_id INTEGER NOT NULL, person_id INTEGER, member_id INTEGER, name TEXT,
  day TEXT NOT NULL, weekly INTEGER NOT NULL DEFAULT 0, until TEXT, from_at TEXT, to_at TEXT, note TEXT, created_at TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS idx_family_visits ON family_visits (family_id);
CREATE TABLE IF NOT EXISTS family_visit_skips (
  visit_id INTEGER NOT NULL, family_id INTEGER NOT NULL, day TEXT NOT NULL, moved INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (visit_id, day));
CREATE TABLE IF NOT EXISTS family_calendars (
  member_id INTEGER PRIMARY KEY, family_id INTEGER NOT NULL, key_hash TEXT NOT NULL UNIQUE, which TEXT NOT NULL, made_at TEXT NOT NULL);
-- Added 2026-12-27: who asked to hear of new notes (at: counted from then on; told: when the
-- last email with notes went), and how many questions a page asked each day. No question or
-- answer is kept anywhere. The counts go after 30 days.
CREATE TABLE IF NOT EXISTS family_note_mail (
  member_id INTEGER PRIMARY KEY, family_id INTEGER NOT NULL, yes INTEGER NOT NULL, at TEXT NOT NULL, told TEXT);
CREATE TABLE IF NOT EXISTS family_ask_counts (
  family_id INTEGER NOT NULL, day TEXT NOT NULL, answered INTEGER NOT NULL DEFAULT 0, no_answer INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (family_id, day));
