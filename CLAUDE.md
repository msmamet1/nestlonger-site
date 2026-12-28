# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

The public marketing site for **www.nestlonger.com** — a matchmaking service connecting families with certified professionals for aging-in-place home modifications (grab bars, ADUs). Hand-written static HTML served by GitHub Pages from the repository root.

This repo is `msmamet1/nestlonger-site`, renamed from `msmamet1/nestlonger` on 2026-12-02. `msmamet1/nestlonger` is now the private repo that runs NestLonger: its agents, specs, decisions, logs and routines. Nothing from it is copied here.

## Commands

There is no build, bundler, package manager, test suite, or linter. `.nojekyll` disables Jekyll processing, so files are served exactly as committed.

```bash
python3 -m http.server 8000        # local preview at http://localhost:8000
python3 tools/fingerprint-css.py   # REQUIRED after any edit to assets/styles.css
python3 tools/build-sitemap.py     # regenerate sitemap.xml after adding/removing a page
git push origin main               # deploy — GitHub Pages publishes from main at repo root
```

### ⚠️ Run `fingerprint-css.py` after every stylesheet edit

Pages link `assets/styles.css?v=<sha256[:10]>`. The hash is derived from the file's
own bytes, so it cannot be forgotten the way a hand-incremented `?v=2` can — but the
script has to be run, and it must run **after** the CSS edit, not before.

Without it, a returning visitor arriving within the 4-hour cache window gets the new
HTML and the old CSS. On `get-matched.html` that used to render as unstyled
browser-default fields with the spam honeypot showing as a visible "Company website"
input on a real form. The honeypot is now hidden by an **inline** style as well as by
`.nl-hp`, specifically so a missing stylesheet cannot expose it — do not remove that
inline style.

`.github/workflows/generated-files.yml` runs both this script and `build-sitemap.py`
on every push to `main` and commits the result back if either changed a file, so a
forgotten run repairs itself. That is a backstop, not a substitute: the site is live
with the stale artifact for the one to two minutes the workflow takes. Run the script
yourself and push one correct commit.

The fingerprint is a query string, not a hashed filename, so `worker/index.js` can keep
referencing `/assets/styles.css` on its error page. The zone's cache level is
`aggressive` (Cloudflare's "Standard"), which includes the query string in the cache
key, so this busts edge and browser caches together.

Preview must be served over HTTP, not opened via `file://` — `404.html` uses root-absolute paths that only resolve from a server root.

### ⚠️ Always purge the Cloudflare cache after changing CSS or any asset

The site is proxied through Cloudflare, which caches static assets for **4 hours**
(`cache-control: max-age=14400`). HTML updates appear straight after a Pages deploy;
`assets/styles.css`, images, and other static files **do not**. Pushing is not enough —
without a purge, visitors and you keep getting the old file, and the change looks like
it silently failed to deploy.

This has already bitten once: a stylesheet edit deployed correctly but Cloudflare served
the previous version for the next several hours.

Purge after every change to `assets/**` — via the Cloudflare MCP:

```js
cloudflare.request({
  method: "POST",
  path: "/zones/11efc27bae375de8ba52baee28ff7a13/purge_cache",
  body: { files: ["https://www.nestlonger.com/assets/styles.css"] }   // or { purge_everything: true }
})
```

or Cloudflare dashboard → nestlonger.com → Caching → Configuration → Purge Everything.

Then confirm the new bytes are actually being served, rather than assuming:

```bash
curl -s https://www.nestlonger.com/assets/styles.css | grep "<something you just added>"
```

## Definition of done

A task is done when every acceptance criterion is verifiably true against the live site at `https://www.nestlonger.com`, not against the repo. Pages deploy in roughly 30 to 60 seconds; assets need a cache purge first, per the warning above. Report the actual HTTP status or rendered output observed.

Matthew works in a local checkout that has diverged from `origin/main` before. Pull and rebase before starting, and say so when you finish.

Specs live in `msmamet1/nestlonger` at `product/specs/`, written by Donny (`product.md`) and executed here. Open both repos in one VS Code workspace rather than copying specs into this one, since everything tracked here is served publicly. Completion notes, research inputs, and measurement baselines are written back to `msmamet1/nestlonger`.

## Architecture

**Standalone HTML pages, no templating.** Seven hand-written content pages (`index`, `grab-bars`, `bathroom-safety`, `adus`, `partners`, `about`, `privacy`), three form pages (`get-matched`, `partner-apply`, `thanks`), and `404.html`. Every page carries its own full copy of the nav, footer, and GA4 snippet.

**Generated pages.** `tools/build-sitemap.py` is the one entry point CI runs (after `build-blog.py`). Before it discovers pages it runs `tools/build-towns.py` (the town pages and `/towns/`, from `towns/_data/*.json`), `tools/build-who-helps-towns.py` (the who-helps town pages, from `who-helps/_data/*.json`), `tools/build-equipment.py` (the equipment spec sheets under `/equipment/`, from `equipment/_data/`), `tools/build-planner.py` (`/adu-planner/`, from the same data files), `tools/build-permits.py` (`/adu-permits/`, from the figures in that script), and last `tools/sync-shared-links.py`. A town page lands by committing its `towns/_data/<town>.json` alone; CI renders the rest. A generator failure prints a CI `::error::` line and does not stop the sitemap.

**Site search.** `/search/` (noindex) searches `search/index.json` in the browser. `tools/build-search.py` writes that file, run last by `build-sitemap.py`: one entry per page, per closed question and per section with an id, staged pages included, so a new page is searchable with nothing to add. What a visitor types is kept after the `#` in the address and is never sent to GA4. `POST /api/search` stores each finished search in D1 `searches`: the words, whether anything was found, the result opened and the day, nothing about who searched. The search and privacy pages say so; change them together. When readers use another name for something the site covers, add it to the `SAME` list in `search/index.html`. When they ask for a page in words that aren't on it ("burnout" for the guide on caring taking over your life), add the words to that page's line in `tools/search-phrases.json`; a new page may need a line there.

**Ask a question.** `tools/build-start-pages.py` also writes `start/guides.json`, the parts of the released guides that the Worker's `/api/family/question` answers from. The route is shut to everyone but the test account until `ASK_OPEN` is True there, which is also the off switch. `ASK_WRITE` and `ASK_READ` add rules for the two models without a Worker deploy. A question and its answer are never stored: the Worker keeps two counts a day.

**The menu, the footer and Browse by topic.** `tools/topics.json` gives every page one place: five topics (House, Care, Money, Paperwork, Tools) and their shelves, plus Local help. `tools/sync-shared-links.py` writes the header menu, the phone menu and the footer from it on every page, including `tools/blog-post.tmpl.html` and the generated pages, keeping each page's path prefix; `tools/build-guides.py` writes `/guides/`. To put a page in the menu, give it a shelf there; never edit a menu by hand. Only live pages are linked, and the menu shows no counts, because a changed menu rewrites every page (`tools/indexnow.py` leaves such pages out). A topic is a `<details>`, so it opens with JavaScript off; the `nl-menu` script closes it and sends `menu_<topic>` or `menu_open`. The bar shows from 1,100 px, the phone menu below that. Running a generator alone leaves its pages without the synced menu until the next `build-sitemap.py`. Any other change to a shared block still means editing every page.

**The trail above each title** ("Care / Help at home") is written by `tools/build-trail.py` from the same list, with matching steps in the page's `BreadcrumbList` where it has one. The five starting pages and the pages on no shelf have none. A new page carries `<div class="nl-eyebrow"></div>` above its `<h1>` or nothing; the script puts the trail there. A "Read next" link can't be the page's own topic start, because the trail already links it. A print rule on a page names `.nl-trail`, not `.nl-eyebrow`.

**Checked dates.** `tools/checked.py`, run by `build-sitemap.py`, writes "Sources last checked December 25, 2026." under the heading "Sources", or the oldest and newest day, and the newest as `dateModified`. It reads the days from the source list ("read December 25, 2026", "retrieved ..."), so change a source's day there when you read it again and nowhere else. Never write the line by hand. Posts, town pages and pages that show their own checked day near the top get none.

**Change dates.** `tools/page_dates.py`, run by `build-sitemap.py`, gives every page in the sitemap the day its own words last changed and keeps the days in `tools/page-dates.json`; never edit a day by hand. A change counts at ten words added or removed, or any figure, price, phone number or date. The days sources were read don't count, and neither do the parts in its `SHARED` list. A new block that a script writes on many pages goes in that list, or every page will say it changed that day; `site-lint.py` warns past 30.

**Phone numbers** in page text are links: `<a href="tel:+16175731250" style="white-space:nowrap">`. Page data keeps plain text and `tools/build-who-helps-towns.py` links it; for a hand-written page run `python3 tools/phones.py <page>`. A fax number is never a link. `site-lint.py` warns about a number that isn't one, and fails on a link to a part (`#id`) its page doesn't have. No link goes inside a `<summary>`: a town page's row keeps its number in the line under it (`nl-faq-call`).

**Plain answers.** A closed answer starts with the answer in 25 words or fewer, has no sentence over 35 words and stays at 120 words. An answer in parts is `<div class="nl-faq-a">` on one line of the file, holding `<p>`, `<ul>` or `<ol>`, with the source last in `<p class="nl-faq-src">Source: ...</p>`. The FAQPage text is the same words, source line included. `site-lint.py` fails when they differ (`python3 tools/faq_words.py <page>` lists them); the data may name in full the source the page gives as a footnote. `python3 tools/plain-check.py <page>` lists what is over; `tools/plain-counts.json` holds each page's record, and `site-lint.py` warns when a page goes over it. After making a page plainer, run `python3 tools/plain-check.py --write`, which only lowers a record.

**Boxes to fill in.** A guide or tool with boxes loads `assets/keep-typing.js` (`defer`, just before `</body>`), which keeps what is typed in the tab's `sessionStorage` and puts it back after a reload, and says "What you type stays in this tab until you close it." `sync-shared-links.py` writes its `?v=`. A page's own script needs only to listen for `input` or `change`. A box that takes inches carries `data-inches="31 or 31.5"` and its `min` and `max`, and the page loads `assets/inches.js` just before its own script, which reads the box with `nlInches`: that adds the fraction box beside it and reads "31 1/2". The three pages that keep more (medicine list, important papers, coming home) use their own storage.

**An agency's form, filled in on the page.** `assets/fill-form.js` writes what a reader types onto the agency's own PDF in their browser; nothing typed is sent. The page holds the boxes (`<div class="nl-fill" data-fill="assets/forms/<form>.json" hidden>`), the JSON says where each box's words go, and the PDF beside it is the agency's file unchanged. The library in `assets/vendor/` loads only when the button is pressed. The page loads `keep-typing.js` after it. The first is on `paperwork.html`; copy its markup. A place on a form that has its own boxes names one with `"field"`, joins several of the page's boxes with `"from"`, ticks one with `"choose"`, and is used for some answers only with `"when"`; `"as"` turns a date, a phone or a one-line address into the form's own boxes, `"front"` puts a cover sheet first, and `{which}` in `data-fill` lets one question pick between two forms (every option is listed at the top of the script); a second form on the same page reads the first one's boxes by their `data-word`. "todo" and "called" are what is left to do once it is made, offered to the family page (every form has them; a detail may come from the page with "due"); `data-fill-people` on the box names the boxes that take a name and phone from the family page; "since" is the first year a date may have; "pages" keeps only those pages of a file with no boxes of its own. A page that loads the script loads `family-add.js` before it. The script drops the Adobe-only layer (XFA) some agencies add, or other viewers show an empty form. Look at the finished PDF before shipping a new one.

**Days on a letter.** `assets/days.js` counts days from a date: `nlDays.by(day)` gives the day in words, and the working day to aim for when it falls on a weekend or a state holiday. Load it just before the page's own script (`sync-shared-links.py` writes its `?v=`). First used by `#hearing-form` on the guide to MassHealth for seniors. The letters themselves are one list there, `nlDays.letters` (how long each gives, the to-do, the phone), read by the benefits check and by "Did a letter come?" on the family page: change a rule or add a letter in that list only. Never show a day in the past as a day to act.

**Send this page.** `assets/send-page.js`, put on every page with "Read next" by `sync-shared-links.py`, builds the line above it. A page whose last section has its own print button gets no second one.

**Printing a page.** `assets/print-page.js`, put on every guide, post, pillar and town page by `sync-shared-links.py`, gets a page ready when a reader uses the browser's own Print: closed questions and rows print open (over 12 questions, only the ones the reader opened, the rest by title), empty boxes stay out, and the last line gives the address and the day. It sets `nl-page-print` on the body; the rules are in the `PRINTED PAGES` section of the stylesheet, and nothing changes on screen. A page that lays out its own paper goes in `OWN_PAPER` in that script. A print button's own class ends in `-print` or `-paper`, which keeps these rules off.

**Pictures for shared links.** Every page but the forms and `404.html` names a 1200 by 630 picture, `assets/share/<page>.jpg`, with its shelf and its `<h1>`. `tools/build-share-pictures.py` draws the ones whose words changed; it needs Pillow, so run it by hand after adding a page, changing an `<h1>` or moving a shelf, then `build-sitemap.py`, where `tools/build-share-tags.py` writes the `og:image` and `twitter:image` tags. Never write those by hand. Until it is drawn a new page names `nestlonger.jpg`, and `site-lint.py` warns. Four pages keep a photo (`PHOTOS` in `tools/share_pictures.py`).

**Read next and On this page.** `tools/build-read-next.py` writes the three "Read next" links at the end of every page from `tools/read-next.json`, and `tools/build-on-this-page.py` writes the jump list on long pages from `tools/on-this-page.json`; `build-sitemap.py` runs both. A new page needs an entry in the first file (released pages only as targets) and, when it is long, in the second. On a guide or a post the list stands beside the text from 1,100 px and stays on the screen; one that has five or more section headings with ids and no entry gets a list for that width only. A guide that opens with steps puts them in `<ol class="nl-band-steps">` right after the lede and gives each step's heading `data-step="1"`, never "1." in the words. A line on what the page is not is `<p class="nl-post-note">`. The rules are in `GUIDES AND POSTS` in the stylesheet. A block added to every page is hidden in the `@media print` rule of `assets/styles.css`, or it prints with every sheet.

**The shared blocks are not byte-identical**, so blind find-and-replace across pages will corrupt them. Per-page variations to preserve:

- nav CTA target and label (`Get a free plan` → `start/?src=<page>`, with topic labels on service page body buttons; `get-matched.html` only redirects to `/start/` since 2026-12-04, except partners → `Apply to join` → `partner-apply.html`); form pages have no nav CTA at all
- the marks for where the reader is: `is-here` on the topic, in the bar and in the phone menu, and `aria-current="page"` on the page's own link
- `404.html` uses root-absolute paths (`/adus.html`, `/assets/styles.css`); all other pages use relative paths (`adus.html`); `blog/` uses `../`

**Mobile nav** is a native `<details class="nl-nav-mobile">` disclosure inside `.nl-nav-links`, shown below 1,100px. Because its links are nested inside `.nl-nav-links`, every rule targeting the inline bar links is scoped with `>` (`.nl-nav-links > a:not(.nl-btn)`). Dropping that combinator makes the mobile rule `display: none` hide the panel's own links, and the menu opens as an empty box. All menu and footer group rules are in the `MENU AND FOOTER GROUPS` section of the stylesheet. With larger text the yellow button wraps out of the bar and is hidden there; the script `nl-menu` takes it out of the Tab order, and it is always the first row of the phone menu. Every page must fit a 320 px screen with text at 200%: a table scrolls inside itself below 23 em, and a new grid needs `minmax(0, 1fr)` or `min(…, 100%)`.

**Lead capture uses no third-party form service.** Three native HTML forms post same-origin to `/api/*`, handled by a Cloudflare Worker (`nestlonger-forms`) that writes to a D1 database (`nestlonger-leads`) and answers with a 303 to `thanks.html`. No JS is needed to submit. Worker source is in `worker/`; see README "Lead capture → The backend" for the deploy and query commands.

This only works because **the zone is proxied through Cloudflare** — the Worker intercepts `/api/*` before the request reaches GitHub Pages. If the proxy is ever switched to DNS-only, every form silently breaks.

The per-vertical routing that Tally's `data-source` used to provide now rides on `?src=` in the CTA href; four lines of inline script on `get-matched.html` copy it into a hidden `source` field, falling back to `site` without JS. Sources in use: `homepage`, `grab-bars`, `adus`, `about`, `privacy`, `404`, plus `newsletter`.

Spam protection is a `website` honeypot plus per-IP rate limiting in the Worker — deliberately no CAPTCHA, since Turnstile would reintroduce a third-party script.

⚠️ **Cloudflare Bot Fight Mode must stay off.** It was enabled until 2026-08-11. Free-plan Bot Fight Mode has no verified-crawler exemption, and it would block form POSTs to the Worker, so it stays off. It was previously blamed for the site's near-zero search traffic. That is false. Search Console shows Googlebot smartphone fetched `grab-bars.html` successfully on 8 August 2026 and indexed it, with crawl allowed and indexing allowed, three days before the mode was disabled. The 0 organic keywords and 3 impressions over 3.5 months is a ranking problem, not an access problem, which is an ordinary result for a three-month-old domain with thin content and a spam-only link profile. No separate write-up was kept; this paragraph and the Corrected findings section of `product/specs/README.md` in `msmamet1/nestlonger` are the record.

Two further Cloudflare settings were corrected on 2026-08-11 and must not regress.

**AI Scrapers and Crawlers (`ai_bots_protection`) must stay `disabled`.** When set to `block` it disallowed ClaudeBot, GPTBot, Google-Extended, CCBot, meta-externalagent, Amazonbot, Applebot-Extended, and Bytespider. Answer-engine citation is the primary traffic strategy for this site, so blocking those agents defeats the plan.

**Managed robots.txt (`is_robots_txt_managed`) must stay `false`.** When true, Cloudflare injected its own robots.txt over the one in this repo, so editing `robots.txt` here had no effect on what was served. If a robots.txt change appears not to deploy, check this setting before debugging anything else.

Disabling the AI crawler block also removed Cloudflare's `Content-Signal` directives, including `ai-train=no`, which was a rights reservation under Article 4 of the EU copyright directive. That removal was intentional.

**Analytics**: GA4 `G-D2CB1LRG5P`, inline on every page including 404. Each snippet sets `window['ga-disable-G-D2CB1LRG5P'] = true` when `navigator.webdriver` is true, so headless verification browsers (Playwright, the build loop's live checks) send no hits and GA4 sessions stay readable as real visitors. Since 2026-12-17 the same line also disables GA4 for user agents that name a crawler (bot, crawl, spider, slurp, headless, lighthouse) or carry neither `AppleWebKit` nor `Firefox`, which GA4 reported as "Mozilla Compatible Agent" crawler sessions. Keep that line, whole, in every page, `tools/blog-post.tmpl.html` and `tools/build-towns.py`. The forms Worker also runs on page paths (route `www.nestlonger.com/*`, fail open) and prepends a GA4-off script to pages served to cloud data-center networks (`CLOUD_ASNS` in `worker/index.js`); everyone else gets the page untouched.

**Style check.** `tools/style-lint.py`, run by `site-lint.py`, stops a typed text size, color, corner, shadow or space with no comment that says why, a pasted `<style>` rule the stylesheet or another page has, a page's own block over 1,000 bytes, a skipped heading level and a second `<h1>`; it names the token to use. What was there before is held in `tools/style-counts.json`, which only goes down: after a cleanup run `python3 tools/style-lint.py --write`.

**Styling** is one consolidated `assets/styles.css` (~900 lines), organized by `/* ===== SECTION ===== */` comments — design tokens first, then the shared UI kit (nav, buttons, sections, stats, steps, footer), then page-specific blocks (`HOMEPAGE`, `PARTNER PAGE`, `ABOUT PAGE`, `PRIVACY PAGE`, `404`), with `RESPONSIVE` last. Everything is driven by `--nl-*` custom properties in `:root` (colors, semantic aliases, type, spacing, radius, borders, shadows) — use the existing tokens rather than introducing raw hex values or new one-off variables. A size, space (4, 8, 16, 24, 40, 56, 72), corner (fields, buttons and cards `m`, tiles `l`, panels and photos `xl`) or shadow is a token; a typed one carries a comment that says why. A page part whose class leaves every page goes from the stylesheet too. A rule that two pages need goes in `PARTS SHARED BY PAGES`, the last section (stacked tables, tool cards, form boxes, print sheets, charts in posts), never in a `<style>` on the pages; `style-lint.py` fails on one. A page that prints on its own margins has a class on the body: `nl-paper` (0.6 in), `nl-paper-55` or `nl-paper-50`. The token names predate the 2026-12 Evergreen look (`--nl-sage` is deep green, `--nl-terracotta` is the green for figures); go by the role noted beside each. The `EVERGREEN 2026-12` section, just before `PRINT`, sets the green header, the green opening band, the yellow button on green and the homepage, and wins over the older rules above it. Fonts are self-hosted: Literata (headlines) and DM Sans as Latin-subset `woff2` files in `assets/fonts/`, declared with `@font-face` at the top of the stylesheet, and every page (plus `tools/blog-post.tmpl.html` and `tools/build-towns.py`) preloads the Literata file. No page loads Google Fonts; do not add the link back.

Class names are all `nl-` prefixed and semantic (`nl-vert-card`, `nl-row`, `nl-quickcheck`). There is no utility-class system.

## Brand and copy

The brand guide lives **outside this repo**, in `msmamet1/nestlonger` at `brand/` — it is the source of truth for voice, palette, type, and UI patterns, and it is prescriptive, including a **Never Say** list (notably: "loved one", "senior/elderly", "journey", "seamless/robust/holistic", "empowering families to"). Read it before writing any user-facing copy or adding visual components; ask for it if `msmamet1/nestlonger` is not attached to the session.

Write for the adult child, not the aging parent. Clear, warm, practical.

## No unsourced statistics

Every numeric claim on a public page carries an inline attribution to a named, linkable source, or it does not ship. This applies to body copy, headings, the `description` / `og:description` / `twitter:description` trio, image alt text, and JSON-LD.

The category is health-adjacent, where an inaccurate efficacy or coverage claim is a trust and compliance liability rather than just a missed ranking. Answer engines also preferentially cite pages that attribute their claims, which makes this the cheapest AEO improvement available.

If a task hands you a claim without a citation, stop and flag it. Do not source it yourself, do not infer a source, do not substitute a similar figure from a different study. The "reduces falls by up to 80%" claim is what happens without this rule. It is attributed across the web to a CDC study that does not exist, and it originates as a misread of a statistic about where falls occur rather than what prevents them. It was removed from `grab-bars.html`, then found again eight days later on `about.html`, which is why the sweeps below are scoped by claim rather than by page.

Insurance and public-program coverage claims carry a further rule. State the plan year, and never assert that a specific plan covers a specific modification. CMS narrowed Special Supplemental Benefits for the Chronically Ill for 2026, and coverage now depends on plan, county, plan year, and documented condition.

Before committing any content change, run `python3 tools/claim-lint.py --staged`. Before every push, run `python3 tools/claim-lint.py --branch` (the lines your branch adds over `origin/main`, the same check CI runs) and, for a page change, `python3 tools/site-lint.py` after the generators; push only when both exit 0. The Claim check workflow runs only on pull requests and pushes to `main`, not on other branch pushes, because a red run on every `claude/*` push emailed Matthew a failure notice each time; checking locally is what replaces it. It checks the added lines for numbers with no source nearby, bare scope quantifiers and coverage claims, and `.github/workflows/claim-check.yml` runs the same check on every push. A reviewed exception is marked on the line with `<!-- claim-ok: why -->`. It is a floor, not the rule: a clean run does not make a claim sourced. The same workflow also renders the generated pages and runs `python3 tools/site-lint.py` over the whole site, which fails on any JSON-LD block that does not parse or any internal link or asset that resolves to no file; run it locally after the generators before pushing a page change. When either Claim check job fails on `main`, `.github/workflows/lint-wake.yml` wakes the build routine to fix it; fix commits carry `[lint-fix]` in the message, and a failure on a `[lint-fix]` commit wakes nothing.

**Search guard.** Before every push that changes a page, after the generators, run `python3 tools/search-guard.py`. It sets each changed page beside `origin/main` and fails when one lost something it is found by: its title, `<h1>`, canonical, data types or an `id`; a link, a source, a closed question or a figure; a searched word (`tools/search-words.json`) in a heading or the first 100 words; or over 15% of its text. Moving them is fine. When a loss is meant, a corrected phone number for example, say why in the commit message: `[guard-ok: why]`, or `[guard-ok: titles]` for a title. The Claim check workflow runs it on every pull request and push to `main`.

### Bare scope quantifiers

A bare scope quantifier is a statistic. "Most", "many", "a lot of", "usually", "often" and "commonly" all assert a proportion without stating one, and they are subject to the no-unsourced-statistics rule exactly as a percentage is. Do not soften an unsourceable "most" to "many"; that is the same claim with a smaller number. Either state the real figure with a source, or make the sentence about something you can support. The site has produced eight of these; assume there is a ninth.

Two things are not in this class and are always fine. Statements about NestLonger's own service ("usually within one business day", "we typically respond within two business days") are first-party operational commitments, not claims about the world. Quantifiers that weaken a claim rather than carry it ("estimates vary widely", "nearly all of that research comes from California") are hedges, and removing them would make the sentence less accurate, not more.

### Coverage claims

A coverage claim is any statement that an insurer, plan, or benefit program covers, reimburses, is likely to cover, or commonly covers anything. This includes prevalence claims ("most families", "a lot of plans"), likelihood badges ("often covered"), and adjectives that imply coverage ("insurance-friendly"). Do not publish one. Statements about what NestLonger does, such as checking a plan or helping submit, are not coverage claims and are always fine.

Coverage claims hide in eight places, and a fix that touches only one of them is not a fix: headings, hero stat labels, trust bars, badges and tags, card body copy, FAQ answers, JSON-LD of every type, and meta descriptions. Sweep all eight.

This rule exists because three consecutive specs each removed the same class of claim from one artifact and left it standing on another — the JSON-LD, then the card copy, then the heading, stat label, and trust bar above them. Scope by claim, not by component.

**One named exception (Marty, `decisions.md` in `msmamet1/nestlonger`, 2026-12-01, extended 2026-12-02).** It covers seven programs only: the Medicare Savings Program (spec `medicare-savings-program-massachusetts`), Home Energy Assistance, HEAP or fuel assistance (spec `fuel-assistance-massachusetts`), Massachusetts Paid Family and Medical Leave, PFML (spec `massachusetts-paid-family-leave`, added 2026-12-02), Extra Help, the federal program that helps pay Medicare prescription drug costs (added 2026-12-02), VA Aid and Attendance and Housebound, the additions to a VA pension (added by the COO 2026-12-14, approved by Matthew), Prescription Advantage, the state program that helps with prescription drug costs, and Chapter 115, the state's benefits for veterans and their dependents (both added by Matthew 2026-12-27), all on `paying-for-it.html`. For these seven, a page may say what the program pays in general, in words quoted from and linked to the program's own state page, with the program year stated. Every other limit stands: no line says a parent or a reader qualifies or what a family would get, no line says an insurer, employer or plan pays or covers anything, every income limit or dollar figure carries its source and year inline, and the same limits hold in all eight places listed above. The lines carry `<!-- claim-ok: MSP/HEAP exception, decisions 2026-12-01 -->` or `<!-- claim-ok: PFML exception, decisions 2026-12-02 -->` or `<!-- claim-ok: Extra Help exception, decisions 2026-12-02 -->` or `<!-- claim-ok: VA Aid and Attendance exception, decisions 2026-12-14 -->` or `<!-- claim-ok: Prescription Advantage exception, decisions 2026-12-27 -->` or `<!-- claim-ok: Chapter 115 exception, decisions 2026-12-27 -->` where the lint fires. For PFML the source is the Department of Family and Medical Leave's mass.gov pages and the year is the benefit year or calendar year the page states. For Extra Help the source is Social Security's own ssa.gov pages, not a state page, and the year is the date the page was read or the date the ssa.gov publication carries. For VA Aid and Attendance the source is the VA's own va.gov page, the date is the date the page was read with the page's last-updated date, and no dollar figure is stated. For Prescription Advantage and Chapter 115 the source is the program's own mass.gov page, with the date it was read. While the state's page says Prescription Advantage takes no new applications after September 11, 2026, any line on that program says so first and never suggests applying. Any eighth program that wants the same treatment goes back to the COO; it does not extend this paragraph.

**Medicare and VA guides (added by the COO 2026-12-23, approved by Matthew 2026-12-24).** The same treatment covers what Original Medicare and the VA caregiver programs pay for in general, on four guides only: `/guides/medicare-home-health/`, `/guides/medicare-rehab-after-hospital/`, `/guides/va-caregiver-programs/` and `/guides/medicare-home-equipment/`. The words are quoted from and linked to the program's own page on medicare.gov or va.gov, with the date read and the year; for `/guides/medicare-home-equipment/` the CMS national coverage list on cms.gov (sections 280.1 and 280.4, equipment only) is a source beside medicare.gov. That one guide may also give the prices in Medicare's own equipment fee schedule on cms.gov (the DMEPOS fee schedule), with its rental rule, each price linked and dated with its quarter, and it says that being on the list doesn't mean Medicare pays (added by Matthew 2026-12-26). What the program says it does not cover may be stated on the same terms. Medicare's published cost amounts may appear with their year and link; no VA stipend amount appears. Original Medicare only: nothing about Medicare Advantage, an insurer or an employer, and no line that a parent or reader qualifies or what a family would get. The lines carry `<!-- claim-ok: Medicare and VA guides exception, decisions 2026-12-23 -->` where the lint fires. Any other program that wants the same treatment goes back to the COO; it does not extend this paragraph.

**Mass Save guide (proposed by the COO, approved by Matthew 2026-12-25).** The same treatment covers what the Mass Save program offers, on one guide only: `/guides/mass-save-for-a-parents-house/`. It may state the program's rebate amounts, income lines, no-cost offers and 0% loan (the loan added by Matthew 2026-12-26) in the program's own terms, each linked to its page on masssave.com, with the date read and the program year. No line says that a parent or a reader qualifies, or what a family would get, and the guide says the program decides. The lines carry `<!-- claim-ok: Mass Save exception, decisions 2026-12-25 -->` where the lint fires. Any other page or program that wants the same treatment goes back to the COO; it does not extend this paragraph.

## When adding or renaming a page

1. Run `python3 tools/build-sitemap.py` — **never hand-edit `sitemap.xml`**. It discovers pages from the filesystem and skips anything with a `noindex` meta tag.
2. Put the page on one shelf in `tools/topics.json` (a blog post: the `shelf` line in its front matter). The menu, the footer and `/guides/` are written from it, and `site-lint.py` fails on a page that is missing, listed twice or gone
3. A new guide or post needs three sentences in `tools/page-links.json`, each at the end of a section on another page where the question comes up. `tools/build-page-links.py` writes them the day the page is out, and `site-lint.py` warns about a live guide or post that fewer than three pages link in their text
4. Pick a `?src=` value for its CTAs
5. Set canonical, OG, and Twitter meta to the `https://www.nestlonger.com/…` absolute URL
6. Reference the shared schema `@id`s rather than redeclaring the Organization
7. Keep `<title>` to 61 characters and the description to 160, the words people search for first; `site-lint.py` fails over that. The site's name goes after a title only when both fit in 60. The `<h1>` may be longer. A blog post with a long title gives the short one as `search_title` in its front matter

Blog posts are generated from markdown, not hand-authored HTML. Commit one file, `blog/_posts/<slug>.md` (YAML front matter plus a markdown body), and nothing else; on push, CI runs `tools/build-blog.py` to render `blog/<slug>.html` from `tools/blog-post.tmpl.html`, rewrite the post list and Blog JSON-LD on `blog/index.html`, and update the blog section of `llms.txt`, then the sitemap and fingerprint scripts run and the bot commits the result. The full field table and the validation rules are in README, "Adding a blog post". A future-dated post renders with `noindex` and stays out of the index, `llms.txt`, and the sitemap until its date passes, so drafts can be committed ahead of time. Preview locally with `pip install markdown` then `python3 tools/build-blog.py`.

## SEO artifacts

`robots.txt` points at the sitemap; `CNAME` pins the custom domain, do not remove it. `24a41b651e8616f0bf3d990277d8ca10.txt` is the IndexNow key file, do not remove or rename it: `.github/workflows/indexnow.yml` runs `tools/indexnow.py` after every push to `main` and sends the changed sitemap URLs to IndexNow (Bing and the engines that share it). `llms.txt` is the AEO site summary and page index — update it when pages are added or their purpose changes.

**GitHub Pages serves every file in this repository**, with no way to make one private. Internal working documents therefore do not belong here — the brand guide and the Google Search Console disavow list were moved out to `msmamet1/nestlonger` for exactly this reason. Anything added here should be assumed public.

The disavow list is maintained in `msmamet1/nestlonger`. The rule that matters when editing it: **disavow uploads replace the live list rather than merging into it**, so that file is the cumulative source of truth — merge new Ahrefs exports into it and re-upload the whole thing, never upload a raw export. As of 2026-08-11 the live list is 422 domains / 0 URLs.
