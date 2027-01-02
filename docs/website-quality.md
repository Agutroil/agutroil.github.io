# Agutroil website quality

Nythara is the only concrete project presented on the public website. Do not
add other project cards, sliders, archived or experimental project lists, or
automatic GitHub repository listings. Anton Deister / Agutroil, Linux,
development, general skills and the GitHub profile remain part of the portfolio.
Preserve existing assets that may be used elsewhere. Static and browser checks
guard this publication policy.
The game snapshot remains `b2bac4d`. Website work uses the published snapshot;
it never opens the private game checkout. No gameplay, account system, tracking
or data collection is added.

## Build and check

The deployed website remains plain HTML, CSS, JavaScript, images and JSON. Node
packages are development tools only and are excluded from GitHub Pages.

From the repository root:

```bash
python3 tools/build_site.py
python3 tools/build_site.py --check
python3 -m unittest discover -s tools -p 'test_*.py'
python3 tools/nythara_previews.py
python3 tools/check_website.py --report
python3 tools/sync_faltora.py --check
python3 tools/check_seo.py
python3 tools/check_accessibility.py
python3 tools/check_search_budget.py
python3 tools/check_search.py --json search.json
python3 tools/check_release.py --json release.json --html release.html
TEST_CHROME=/usr/bin/google-chrome python3 tools/check_performance.py --json performance.json
```

`check_website.py` checks generated output freshness, internal URLs and fragments,
assets, duplicate IDs, heading levels, image dimensions and alt attributes,
canonical and social metadata, JSON-LD syntax, sitemap coverage, JavaScript
syntax, privacy patterns and size budgets. It uses Python's standard library and
Node's syntax checker; it makes no network requests.

`tools/build_search.py` builds `/suche/` and `/en/search/` plus the static
`assets/search-index.json` from the built public pages only; repository documentation is excluded from public search.
`tools/check_search.py` checks the index fields, anchors, required pages,
normalization, filter controls and counts, all 512 filter combinations per
language, URL history and reload, keyboard shortcuts and result selection,
no-JavaScript fallback with area links, all-footer search links, sitemap entries,
index and page-size budgets, browser hit times and 44-pixel targets at 390 and
1366 pixels. Search time runs three times per term; the median per term is
gated against the unchanged 250 ms ceiling and the average of medians against
80 ms, while the worst single sample is reported separately and does not fail
alone. Details are in [website-search.md](website-search.md).

`tools/check_acceptance.py` runs the combined acceptance: all DE/EN pages at
320, 390, 768, 1366 and 1920 pixels, links, menu, images and galleries,
console/network checks, search hits and misses, the no-JavaScript index list,
feeds, sitemap, legal pages, version consistency and changelog scope.

Faltora releases are capped by `tools/faltora-freigabe.json`. `tools/sync_faltora.py`
reads the ceiling, filters source data above it and fails if existing portfolio
content exceeds it. Only Anton Deister or the portfolio maintainer raises the
ceiling; the sync never raises it itself. The release process and required
rebuild/check steps are documented in [website-release.md](website-release.md).

The `Website checks` workflow runs these static checks and the existing Python
tests on GitHub-hosted Ubuntu runners for pull requests and main updates. It has
read-only repository permissions and does not use the game project's runner.
The publication guard covers Sprint 27 through Sprint 31 across the entire
published website; changing that ceiling requires a fresh merge/publication review.

For browser checks:

```bash
npm ci --prefix tools
npx --prefix tools playwright install chromium
python3 -m http.server 8792 --bind 127.0.0.1
# In another terminal:
npm run browser --prefix tools
node tools/measure_nythara_lighthouse.cjs
```

Set `CHROME_PATH` to an installed Chromium/Chrome executable when needed. Set
`QA_BASE` to test another local origin or the deployed site. Reports and screenshots
stay under `.git/nythara-quality/` and `.git/complete-quality/`, outside the published files. The browser checkers
covers 320, 360, 390, 430, 768, 1024, 1280, 1440, 1920 and 2560 CSS pixels, landscape,
actual 200% Chromium browser zoom and reflow, long labels, all detail routes, relationships, Copy Link,
keyboard controls, modal focus, reduced motion, JavaScript-free Codex content and
WCAG A/AA checks with axe. The portfolio suite additionally checks the homepage,
404, mobile menu states, no-JavaScript navigation, shared footer and all 76 static
entry/category/catalogue pages at mobile and desktop widths. Browser automation complements manual screenshot review;
it cannot establish accessibility for every assistive technology.

Lighthouse uses its unmodified mobile and desktop profiles. Scores vary with CPU,
network and browser version. The basic Python server has neither compression nor
production cache headers; final live measurements include GitHub Pages delivery.
There is no browser-specific content, audit detection or score manipulation.

## Static Codex URLs

`tools/build_site.py` builds the homepage and 404 from their templates, synchronizes
the marked shared footer on the hand-authored Nythara page, then runs the Codex
generator. Its `--check` option checks freshness without writing. The shared footer
has one source in `tools/templates/site-footer.html`; labels follow the page language.
Common colors, spacing, typefaces, radii and footer presentation live in
`assets/design.css`. Nythara retains its existing green palette and current art.
Portfolio-specific presentation and the small progressive menu are separate files.
Only the stylesheet inside `noscript` expands navigation without JavaScript, so
normal rendering does not shift when the deferred menu script runs.

`tools/build_nythara_pages.py` reads only the already-public JSON snapshot. It
never opens the game checkout. Run it after updating the snapshot or preview map;
`--check` verifies freshness without writing anything.

The current 74 category records represent 63 unique entities. Equipment aliases
share their equipment page with the corresponding item; boss aliases share their
boss page with the corresponding monster. Each entity has one canonical page.
Slugs come from stable record IDs, so a display-name change does not change URLs.
The generator also creates 12 category pages, one catalogue index, the sitemap,
a permalink lookup, the prerendered interactive landing page and a combined runtime JSON catalogue.

Every generated page contains its title, description, canonical and social
metadata, visible facts, preview, breadcrumb navigation, `BreadcrumbList` data,
related entries and a link into the interactive Database. All useful content is
available without JavaScript. Hash routes, search, filters, sorting and Copy Link
continue to work in the interactive Database. Its dedicated permalink link opens
the canonical entry page; Copy Link keeps sharing the current interactive route.

Do not edit generated HTML by hand. Entry templates live in `tools/templates/codex.html`; the Database landing templates are
`tools/templates/database-home.html` and `tools/templates/database-home-content.html`. The manifest limits stale-page cleanup to previously
generated files carrying the generator marker.

## Assets and budgets

See [the size report](website-asset-sizes.md) for measured production totals and
the largest 20 files. Published totals exclude development files and preserved
historical PNG/SVG originals explicitly listed in `_config.yml`; these remain in
Git, and profile README image links still resolve through their intended host.

The initial production candidate set was 22,713,882 bytes (21.662 MiB): Nythara
8,146,595 bytes and Database 405,758 bytes. That included large original PNGs.

- The two green backgrounds and four current creature captures are protected
  by SHA-256 checks in `tools/website-budgets.json`. All 35 current runtime images
  additionally have registry checks for approved stable IDs, checksums and 1600×900
  dimensions. Superseded sprite previews and runtime screenshots were removed only
  after their production references reached zero.
- The current runtime library uses WebP at quality 86, effort 6. Its 35 full frames
  total 2,322,056 bytes. The source JPEG masters remain in their original repository;
  the website serves its own optimized copies and full-image targets.
- Only the hero gains AVIF, at 800 and 1600 pixels, quality 70, effort 6. The small
  variant is 45,908 bytes; the large is 115,488 bytes. JPEG remains the social-card
  image and fallback. No unnecessary third format is generated for each capture.
- The older representative world-art WebP shrinks from 2,430,781 to 308,546 bytes;
  the Agutroil background shrinks from 2,562,378 to 374,504 bytes. Both keep their
  original dimensions. The new green backgrounds are untouched.
- Root-page PNG delivery uses WebP. Original PNGs stay in Git for the
  profile README/history and are excluded from the Pages build. The small header
  portrait is 120×120, sufficient for its 36-pixel display at 3× pixel density.
  The main portrait is now 560×700; the brand social image is 1280×480 and the
  portfolio background is 1280×720. These three deliveries save 611,080 bytes.
  The obsolete `banner.webp` delivery had no consumer references and was removed,
  saving a further 162,576 bytes. The original profile banners remain in Git.
- Photos and artwork remain raster images; text stays browser-rendered, icons
  remain SVG, and current runtime captures retain their full 16:9 composition.

Enforced production limits are 2 MiB per image and 500 KiB per background. Prefer
under 300 KiB for routine previews. The shared world artwork is about 301 KiB,
retained at quality 90 rather than recompressed to save a marginal few bytes.
Use no external runtime JS, tracking libraries or backend dependency. Keep new
assets far below hosting and Git object limits. Do not rewrite history.

The [GitHub Pages limits](https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits)
allow up to 1 GB published output and a ten-minute deployment; this site stays far
below both. The pre-pass Git object report was 11.50 MiB loose plus 10.94 MiB packed,
with no garbage. Use `git count-objects -vH` to measure the current object database;
local ignored browser reports and Node dependencies are not repository objects.

## Rendering and accessibility decisions

### Performance budgets and layout stability

`tools/check_performance.py` measures each route in a fresh browser context with 4× CPU throttling, Slow 4G (1.6 Mbit/s down, 750 kbit/s up, 150 ms RTT), cache disabled and a local uncompressed static server. It checks two profiles: desktop at 1366×768 and mobile at 390×844. A hard CLS ceiling of 0.10 applies to every measured route on both profiles; the existing desktop LCP, CLS and byte budgets remain unchanged, and mobile has additional hard LCP ceilings in `MOBILE_BUDGETS`. The search routes `/suche/` and `/en/search/` are included alongside the home, project, news, changelog, legal and 404 routes. Run it with `TEST_CHROME=/usr/bin/google-chrome python3 tools/check_performance.py --json performance.json`.

Layout space is reserved before images load: HTML width/height attributes are combined with explicit `aspect-ratio` on home, project card, gallery, hero and news images, and the project hero uses a 16:9 CSS ratio. Filter forms are present in the HTML from the start and no longer revealed late by JavaScript, so filter bars, result counts and lists do not shift. Search filters use a native collapsible `<details>` block with labelled checkboxes and 44-pixel targets, so opening them never shifts the initial view and mobile widths stay free of overflow. Home filter controls and the “expand all” button are also visible from the first paint. The gallery dialog carries the thumbnail's responsive `srcset` with `sizes="95vw"` and loads a screen-appropriate size instead of the 1920-pixel original on phones.

Home and gallery images have complete `srcset`/`sizes` coverage with AVIF and WebP sources plus a WebP fallback. Below-fold images use `loading="lazy"` and `decoding="async"`; only the visible LCP image (home portrait, project hero, news hero, or 404 illustration) keeps `fetchpriority="high"`. Text and the small legal-page logo no longer claim high fetch priority. The site uses system fonts only, with no external font files or render-blocking font requests, and the existing caching headers and asset hashes remain unchanged apart from updated content hashes.

The hero and sections now appear immediately. Removing scroll reveal observers
avoids initial compositing and delayed content visibility. CSS and JavaScript are
separate readable files; known unused styles and unused state were removed.
The Database loads one generated catalogue instead of a metadata/category request
waterfall. Its landing layout and snapshot counts are generated as HTML and reused
by JavaScript, avoiding an initial DOM rebuild. The catalogue request uses a generated content-hash query
so a new deployment cannot reuse an older cached data snapshot. Search remains synchronous, local
and immediate.

The hero has responsive sources and a matching preload; it is the only image with
high fetch priority. Backgrounds use ordinary preloads. Below-fold images remain
lazy, decoded asynchronously and dimensioned. Dynamic preview containers reserve
space; dialog dimensions come from the opener. Copy feedback reserves its line
height before the status appears, so confirmation does not move the detail body.

Native modal dialogs supply inert background behavior and focus containment. The
close button receives focus; Escape closes and focus returns to the opener.
All pages have a working skip link and reduced-motion support. No fake install
experience or unnecessary web manifest is added; the existing mark supplies the
SVG favicon and Apple touch icon.

The custom 404 uses absolute, local paths so it also works for missing nested
URLs. It is `noindex` and omitted from the sitemap. Its normal `/404.html` URL is
checked separately from an actually missing path, which must return HTTP 404.

### External fixes and homepage details (P-AW25)

`tools/check_website.py` requires `class="wrap faltora-detail"` on both homepages,
the same `home-overview.css` revision in both language versions, valid RSS XML at
every `.xml` address and the six static HTML feed preview pages. Visible feed
links on the eight news, timeline, changelog and project pages point to the
preview pages; the `.xml` addresses remain auto-discovery targets. The obsolete
XSL/CSS feed stylesheets and RSS dialog assets are rejected as dead files.
`tools/test_external_fixes.py` guards the `.faltora-detail` markup, the oval
portrait rules and the feed preview pages, and requires an empty diff after an
in-memory rebuild. `tools/check_accessibility.py` measures every homepage `details`
element closed and open on `/` and `/en/` at 1366x768 and 390x844, and checks the
portrait radius, 7-pixel white ring, rounded corners and a project-link to
Faltora-logo gap of at least 16 pixels. `tools/check_acceptance.py` runs the feed
preview audit in Chromium and Firefox for all six feeds and both languages:
title, at least three entries with date, title, text and link, no raw XML tree,
all HTTP links answer 200, XML parser parity, `rel=alternate` still pointing to
the `.xml` address, complete readability without JavaScript, keyboard reachability
with visible focus, and no horizontal overflow at 390x844. It also checks the
console of all 30 portfolio pages in Chromium.

### Feed preview pages (P-AW27)

Current Chromium removed XSLT processing instructions, so the XSLT feed view
from P-AW26 is not used anymore. Every feed now has a plain HTML preview page
without JavaScript or XSLT: `/projekte/feed/`, `/en/projects/feed/`,
`/neuigkeiten/feed/`, `/en/news/feed/`, `/changelog/feed/` and
`/en/changelog/feed/`. `tools/build_feed_pages.py` derives the preview entries
from the same RSS XML that readers receive. Visible RSS links on the project,
news, timeline and changelog pages point to the preview pages; the `.xml`
addresses stay unchanged and remain the `rel="alternate"` auto-discovery targets.
The XSL/CSS feed files and the old RSS dialog assets (`rss.js`, `rss.css`,
`rss_panel.py`, `feed_xsl.py`) are removed with no processing instructions left.
The preview pages are `noindex` and excluded from the search index and sitemap.
The projects feed includes a factual overview entry alongside its two project
entries so every feed shows at least three entries. All six previews are tested
in Chromium and Firefox for entries, XML parity, links, alternate links,
no-JavaScript readability, keyboard focus and 390×844 overflow; see
[ABNAHME-1.23.0.md](ABNAHME-1.23.0.md).

## Deployment

The existing `pages-build-deployment` workflow publishes from `main` at the
repository root. Use a feature branch and a reviewable PR after the local checks
pass. Respect any required checks or branch rules; merge normally, then verify
the Pages run and the deployed HTML, assets, generated URLs, sitemap and actual
missing-path response. Do not introduce a second hosting system.

Current runtime image policy and stable-ID coverage: [Current runtime previews](nythara-database-previews.md).
