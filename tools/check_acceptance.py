#!/usr/bin/env python3
"""Full acceptance run for the portfolio: all DE/EN pages at five widths.

Checks static output (feeds, sitemap, legal links, versions, changelog scope and
the release ceiling) and browser behavior (console, requests, overflow, menu,
images, galleries, search with and without hits, no-JS index list). Run from the
repository root after build_site.py and build_search.py.
"""
from __future__ import annotations

import functools
import http.server
import json
import os
from pathlib import Path
import re
import sys
import threading
import xml.etree.ElementTree as ET
from urllib.parse import unquote, urljoin, urlsplit

from check_seo import PAIRS, file_for
from site_assets import ROOT
from site_content import load_changelog

BASE = 'https://agutroil.github.io'
WIDTHS = [(320, 568), (390, 844), (768, 1024), (1366, 768), (1920, 1080)]
PAGE_PATHS = list(dict.fromkeys(list(PAIRS) + ['/404.html', '/Nythara/']))
SEARCH_PATHS = {'de': '/suche/', 'en': '/en/search/'}
FEEDS = [
    'neuigkeiten/feed.xml', 'en/news/feed.xml',
    'changelog/changelog.xml', 'en/changelog/changelog.xml',
    'projekte/feed.xml', 'en/projects/feed.xml',
]
LEGAL = {
    '/': ['/impressum.html', '/datenschutz.html'],
    '/en/': ['/legal-notice.html', '/privacy.html'],
}
RSS_PAGES = {
    '/projekte/': 'de', '/en/projects/': 'en',
    '/neuigkeiten/': 'de', '/en/news/': 'en',
    '/neuigkeiten/verlauf/': 'de', '/en/news/timeline/': 'en',
    '/changelog/': 'de', '/en/changelog/': 'en',
}


def run() -> int:
    errors: list[str] = []
    summary: dict = {}

    def fail(message: str) -> None:
        errors.append(message)

    changelog_entries = load_changelog()['entries']
    expected_changelog_count = len(changelog_entries)
    latest_changelog_version = changelog_entries[0]['version']

    # --- Static output: feeds, sitemap, legal pages, release ceiling ---------
    feed_counts = {}
    for name in FEEDS:
        path = ROOT / name
        if not path.is_file():
            fail(f'feed missing: {name}')
            continue
        try:
            root = ET.parse(path).getroot()
        except ET.ParseError as exc:
            fail(f'feed invalid: {name}: {exc}')
            continue
        items = root.findall('.//item')
        if not items:
            fail(f'feed has no items: {name}')
        feed_counts[name] = len(items)
        if 'changelog' in name:
            if len(items) != expected_changelog_count:
                fail(f'{name}: expected {expected_changelog_count} changelog items, found {len(items)}')
            titles = [item.findtext('title') or '' for item in items]
            expected_latest_title = f'Faltora {latest_changelog_version}'
            if not titles or expected_latest_title not in titles[0]:
                fail(f'{name}: latest changelog item is not {expected_latest_title}')
    summary['feeds'] = feed_counts

    try:
        sitemap = ET.parse(ROOT / 'sitemap.xml').getroot()
        locs = [(node.text or '').strip() for node in sitemap.iter() if node.tag.endswith('loc')]
        expected_sitemap = set()
        for route in PAIRS:
            path = file_for(route)
            text = path.read_text(encoding='utf-8')
            robots = re.search(r'<meta\s+name="robots"\s+content="([^"]*)"', text)
            if not robots or 'noindex' not in robots.group(1):
                expected_sitemap.add(BASE + route)
        if len(locs) != len(set(locs)):
            fail('sitemap contains duplicate URLs')
        missing = expected_sitemap - set(locs)
        extra = set(locs) - expected_sitemap
        if missing:
            fail(f'sitemap missing {len(missing)} URLs: {sorted(missing)[:3]}')
        if extra:
            fail(f'sitemap has unexpected URLs: {sorted(extra)[:3]}')
        summary['sitemap_urls'] = len(locs)
    except (OSError, ET.ParseError) as exc:
        fail(f'sitemap invalid: {exc}')

    for url, legal_urls in LEGAL.items():
        html = file_for(url).read_text(encoding='utf-8')
        footer = re.search(r'<footer class="site-footer".*?</footer>', html, re.S)
        if not footer:
            fail(f'{url}: footer missing')
            continue
        for legal in legal_urls:
            if f'href="{legal}"' not in footer.group(0):
                fail(f'{url}: footer misses {legal}')
            if not file_for(legal).is_file():
                fail(f'{legal}: legal page missing')

    # Version, changelog and above-ceiling audit from the existing static check.
    from check_versions import run_checks as version_checks
    version_errors = version_checks()
    if version_errors:
        fail(f'version/changelog audit failed: {version_errors[:5]}')
    summary['static_version_errors'] = len(version_errors)

    # Explicit proof: no unreleased next-minor version string anywhere public.
    release_limit = json.loads((ROOT / 'tools/faltora-freigabe.json').read_text())['abgenommen_bis']
    major, minor, _patch = (int(part) for part in release_limit.split('.'))
    next_minor = f'{major}.{minor + 1:02d}'
    forbidden = re.compile(r'(?<![\d.])' + re.escape(next_minor) + r'\.\d+(?![\d])')
    import subprocess
    config = ROOT / '_config.yml'
    excluded = re.findall(r'^  - (.+)$', config.read_text(), re.M) if config.exists() else []
    names = subprocess.check_output(
        ['git', 'ls-files', '--cached', '--others', '--exclude-standard'], cwd=ROOT, text=True).splitlines()
    public_text = sorted({ROOT / name for name in names
                          if Path(name).suffix.lower() in {'.html', '.css', '.js', '.json', '.txt', '.xml'}
                          and not any(part.startswith('.') for part in Path(name).parts)
                          and not any(name == item or name.startswith(item + '/') for item in excluded)
                          and (ROOT / name).is_file()})
    forbidden_hits = []
    for path in public_text:
        if forbidden.search(path.read_text(encoding='utf-8', errors='ignore')):
            forbidden_hits.append(str(path.relative_to(ROOT)))
    if forbidden_hits:
        fail(f'forbidden unreleased version string found in public files: {forbidden_hits[:5]}')
    summary['forbidden_version_hits'] = len(forbidden_hits)
    summary['public_text_files_scanned'] = len(public_text)

    # --- HTML links: resolve every internal href and fragment ----------------
    from html.parser import HTMLParser

    class Links(HTMLParser):
        def __init__(self):
            super().__init__(convert_charrefs=True)
            self.ids = set()
            self.hrefs = []
            self.resources = []

        def handle_starttag(self, tag, attrs):
            a = dict(attrs)
            if a.get('id'):
                self.ids.add(a['id'])
            if tag == 'a' and a.get('href'):
                self.hrefs.append(a['href'])
            if tag == 'link' and a.get('href'):
                rel = set((a.get('rel') or '').split())
                if rel & {'stylesheet', 'icon', 'preload'}:
                    self.resources.append(a['href'])
            if tag in ('script', 'img') and a.get('src'):
                self.resources.append(a['src'])
            if tag in ('img', 'source') and a.get('srcset'):
                self.resources.extend(part.strip().split()[0] for part in a['srcset'].split(',') if part.strip())

    docs = {}
    for route in PAGE_PATHS:
        path = file_for(route)
        if not path.is_file():
            fail(f'page file missing: {route}')
            continue
        parser = Links()
        parser.feed(path.read_text(encoding='utf-8'))
        docs[route] = parser
    checked_links = 0
    local_targets: set[str] = set()
    for route, doc in docs.items():
        for resource in doc.resources:
            if resource.startswith('http://') or resource.startswith('https://'):
                host = urlsplit(resource).netloc
                if host != 'agutroil.github.io':
                    fail(f'{route}: external resource {resource}')
                else:
                    fail(f'{route}: resource uses absolute production URL {resource}')
        for href in doc.hrefs:
            if href.startswith(('mailto:', 'tel:', 'javascript:')):
                continue
            absolute = urljoin(BASE + route, href)
            parsed = urlsplit(absolute)
            if parsed.netloc and parsed.netloc != 'agutroil.github.io':
                continue
            target_path = unquote(parsed.path) or '/'
            local_targets.add(target_path)
            target = file_for(target_path) if target_path.endswith('/') or target_path.endswith('.html') else ROOT / target_path.lstrip('/')
            if not target.is_file():
                fail(f'{route}: broken internal link {href}')
                continue
            checked_links += 1
            if parsed.fragment and target.suffix == '.html':
                fragment = unquote(parsed.fragment)
                target_route = target_path if target_path.endswith('/') else target_path
                target_doc = docs.get(target_route)
                if target_doc is None and target.name == 'index.html':
                    target_doc = docs.get('/' + target.parent.relative_to(ROOT).as_posix() + '/')
                if target_doc is not None and fragment not in target_doc.ids:
                    fail(f'{route}: unknown fragment link {href}')
    summary['internal_links_checked'] = checked_links

    # --- Browser checks ------------------------------------------------------
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        fail(f'Playwright not available: {exc}')
        sync_playwright = None

    if sync_playwright is not None:
        class Quiet(http.server.SimpleHTTPRequestHandler):
            def log_message(self, *_args):
                pass

        handler = functools.partial(Quiet, directory=str(ROOT))
        server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        base = f'http://127.0.0.1:{server.server_address[1]}'
        visits = 0
        gallery_opens = 0
        search_queries = 0
        nojs_pages = 0
        rss_dialogs = 0
        feed_browser_checked = 0
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch(executable_path=os.getenv('TEST_CHROME'), headless=True)

                def attach(page, label, errors_list, external, failed, bad_status):
                    def on_console(message):
                        if message.type == 'error':
                            errors_list.append(f'{label}: console error: {message.text[:180]}')
                    def on_pageerror(error):
                        errors_list.append(f'{label}: page error: {error}')
                    def on_request(request):
                        if request.url.startswith(('http://', 'https://')) and not request.url.startswith(base):
                            external.append(f'{label}: external request: {request.url}')
                    def on_requestfailed(request):
                        failure = request.failure or ''
                        if 'ERR_ABORTED' not in failure:
                            failed.append(f'{label}: request failed: {request.url} ({failure})')
                    def on_response(response):
                        if response.status >= 400:
                            bad_status.append(f'{label}: HTTP {response.status}: {response.url}')
                    page.on('console', on_console)
                    page.on('pageerror', on_pageerror)
                    page.on('request', on_request)
                    page.on('requestfailed', on_requestfailed)
                    page.on('response', on_response)
                    return errors_list, external, failed, bad_status

                entries = len(json.loads((ROOT / 'assets/search-index.json').read_text())['entries'])

                for width, height in WIDTHS:
                    context = browser.new_context(
                        viewport={'width': width, 'height': height},
                        device_scale_factor=1, reduced_motion='reduce')
                    for route in PAGE_PATHS:
                        label = f'{route}@{width}'
                        page = context.new_page()
                        page.set_default_timeout(5000)
                        local_errors: list[str] = []
                        external: list[str] = []
                        failed: list[str] = []
                        bad_status: list[str] = []
                        attach(page, label, local_errors, external, failed, bad_status)
                        try:
                            response = page.goto(base + route, wait_until='load', timeout=30000)
                            visits += 1
                            if not response or response.status != 200:
                                fail(f'{label}: HTTP status {response.status if response else None}')
                                continue
                            if route == '/Nythara/':
                                # Legacy redirect page: meta refresh leaves the page; HTTP/status checked above.
                                page.wait_for_timeout(250)
                                continue
                            page.wait_for_timeout(40)
                            if page.evaluate('document.documentElement.scrollWidth > innerWidth + 1'):
                                fail(f'{label}: horizontal overflow')
                            # Navigation: menu toggle at narrow widths, keyboard Escape.
                            is_redirectless = route not in ('/404.html',)
                            has_header = page.locator('header').count() >= 1
                            if is_redirectless and not has_header:
                                fail(f'{label}: header missing')
                            toggle = page.locator('#menu-toggle')
                            if toggle.count() > 0 and toggle.is_visible():
                                toggle.click()
                                page.wait_for_function("() => document.getElementById('menu-toggle').getAttribute('aria-expanded') === 'true'")
                                if not page.locator('#nav-links').is_visible():
                                    fail(f'{label}: navigation did not open')
                                if page.evaluate('document.documentElement.scrollWidth > innerWidth + 1'):
                                    fail(f'{label}: overflow with open menu')
                                page.keyboard.press('Escape')
                                page.wait_for_function("() => document.getElementById('menu-toggle').getAttribute('aria-expanded') === 'false'")
                            nav_links = page.locator('header nav a') if has_header else page.locator('footer nav a')
                            if nav_links.count() < 2:
                                fail(f'{label}: navigation links missing')
                            # Open all details and force lazy images to load for the image audit.
                            page.evaluate("() => document.querySelectorAll('details').forEach(d => { d.open = true; })")
                            page.evaluate("() => document.querySelectorAll('img').forEach(i => { if (!i.closest('dialog:not([open])')) i.loading = 'eager'; })")
                            try:
                                page.wait_for_function(
                                    "() => Array.from(document.images).every(i => i.closest('dialog:not([open])') || i.complete)",
                                    timeout=8000)
                            except Exception:
                                fail(f'{label}: images did not finish loading')
                            broken_images = page.evaluate("""() => Array.from(document.images)
                                .filter(i => !i.closest('dialog:not([open])') && (!i.complete || i.naturalWidth === 0))
                                .map(i => i.currentSrc || i.src).slice(0, 3)""")
                            if broken_images:
                                fail(f'{label}: broken images {broken_images}')
                            # Gallery dialog on pages with screenshots.
                            gallery = page.locator('.studio-gallery a, .project-gallery a')
                            if gallery.count() > 0:
                                opener = gallery.first
                                opener.scroll_into_view_if_needed()
                                opener.click()
                                try:
                                    page.wait_for_selector('dialog[open]', timeout=4000)
                                    page.wait_for_function("""() => {
                                        const d = document.querySelector('dialog[open]');
                                        const img = d && d.querySelector('img');
                                        return img && img.complete && img.naturalWidth > 0;
                                    }""", timeout=5000)
                                    fits = page.evaluate("""() => {
                                        const d = document.querySelector('dialog[open]');
                                        const s = d.querySelector('.viewer-stage').getBoundingClientRect();
                                        return s.width <= innerWidth + 1 && s.height <= innerHeight + 1 &&
                                            document.documentElement.scrollWidth <= innerWidth + 1;
                                    }""")
                                    if not fits:
                                        fail(f'{label}: gallery viewer does not fit viewport')
                                    gallery_opens += 1
                                    page.keyboard.press('Escape')
                                    page.wait_for_function("() => !document.querySelector('dialog[open]')", timeout=4000)
                                except Exception as exc:
                                    fail(f'{label}: gallery failed: {str(exc).splitlines()[0][:160]}')
                            # Search interactions at desktop width.
                            if route in SEARCH_PATHS.values() and width == 1366:
                                try:
                                    page.wait_for_function("""() => {
                                        const p = document.getElementById('search-progress');
                                        const input = document.getElementById('search-input');
                                        return p && p.value >= 100 && input && !input.disabled;
                                    }""", timeout=15000)
                                except Exception:
                                    fail(f'{label}: search index did not finish loading')
                                locale = 'de' if route == SEARCH_PATHS['de'] else 'en'
                                terms = ['Faltora', 'große', 'Straße'] if locale == 'de' else ['Faltora', 'search', 'templates']
                                for term in terms + ['zzzzkeinfund']:
                                    result = page.evaluate("""(term) => {
                                        const input = document.getElementById('search-input');
                                        input.value = term;
                                        input.dispatchEvent(new Event('input', {bubbles: true}));
                                        const results = document.getElementById('search-results');
                                        const empty = document.getElementById('search-empty');
                                        return {items: results.querySelectorAll('.search-result').length,
                                                marks: results.querySelectorAll('mark').length,
                                                emptyVisible: !empty.hidden};
                                    }""", term)
                                    search_queries += 1
                                    if term == 'zzzzkeinfund':
                                        if result['items'] != 0 or not result['emptyVisible']:
                                            fail(f'{label}: empty search state failed for {term}: {result}')
                                    elif result['items'] < 1 or result['marks'] < 1 or result['emptyVisible']:
                                        fail(f'{label}: search failed for {term}: {result}')
                        except Exception as exc:
                            fail(f'{label}: {str(exc).splitlines()[0][:180]}')
                        finally:
                            errors.extend(local_errors + external + failed + bad_status)
                            page.close()
                    context.close()

                # Legal pages reachable via footer clicks from both home pages.
                context = browser.new_context(viewport={'width': 1366, 'height': 768}, reduced_motion='reduce')
                for home, legal_urls in LEGAL.items():
                    for legal in legal_urls:
                        page = context.new_page()
                        page.set_default_timeout(5000)
                        local_errors = []
                        attach(page, f'{home}->{legal}', local_errors, [], [], [])
                        try:
                            page.goto(base + home, wait_until='load')
                            page.locator(f'footer a[href="{legal}"]').click()
                            page.wait_for_load_state('load')
                            if not page.url.endswith(legal):
                                fail(f'{home}: footer link did not reach {legal}, got {page.url}')
                            if page.locator('h1').count() != 1:
                                fail(f'{legal}: legal page heading missing after navigation')
                        except Exception as exc:
                            fail(f'{home}: legal navigation to {legal} failed: {str(exc).splitlines()[0][:160]}')
                        finally:
                            errors.extend(local_errors)
                            page.close()
                context.close()

                # RSS dialogs on all eight pages with a visible RSS link.
                context = browser.new_context(
                    viewport={'width': 1366, 'height': 768},
                    device_scale_factor=1, reduced_motion='reduce')
                context.grant_permissions(['clipboard-read', 'clipboard-write'])
                for route, lang in RSS_PAGES.items():
                    label = f'{route}@rss'
                    page = context.new_page()
                    page.set_default_timeout(5000)
                    local_errors: list[str] = []
                    external: list[str] = []
                    failed: list[str] = []
                    bad_status: list[str] = []
                    attach(page, label, local_errors, external, failed, bad_status)
                    try:
                        response = page.goto(base + route, wait_until='load', timeout=30000)
                        if not response or response.status != 200:
                            fail(f'{label}: HTTP status {response.status if response else None}')
                            continue
                        links = page.locator('.news-nav a[href$=".xml"]')
                        if links.count() != 1:
                            fail(f'{label}: expected 1 visible RSS link, got {links.count()}')
                            continue
                        link = links.first
                        href = link.get_attribute('href') or ''
                        absolute = link.evaluate('a => a.href')
                        if not href.endswith('.xml'):
                            fail(f'{label}: RSS link does not point to XML: {href}')
                        link.click()
                        page.wait_for_selector('dialog.rss-panel[open]', timeout=4000)
                        data = page.evaluate("""() => {
                            const d = document.querySelector('dialog.rss-panel[open]');
                            if (!d) return null;
                            const h2 = d.querySelector('h2');
                            const p = d.querySelector('p');
                            const field = d.querySelector('textarea');
                            return {
                                title: h2 ? h2.textContent.trim() : '',
                                hint: p ? p.textContent.trim() : '',
                                value: field ? field.value : '',
                                buttons: [...d.querySelectorAll('button')].map(b => b.textContent.trim()),
                                lang: document.documentElement.lang
                            };
                        }""")
                        if not data:
                            fail(f'{label}: RSS dialog missing after click')
                            continue
                        if not data['title']:
                            fail(f'{label}: RSS dialog title empty')
                        expected_hint = 'RSS-Reader' if lang == 'de' else 'RSS reader'
                        if expected_hint not in data['hint']:
                            fail(f'{label}: RSS hint does not match page language: {data["hint"]!r}')
                        if data['value'] != absolute:
                            fail(f'{label}: RSS feed address {data["value"]!r} != {absolute!r}')
                        expected_buttons = (['Adresse kopieren', 'Schließen'] if lang == 'de'
                                            else ['Copy address', 'Close'])
                        if data['buttons'] != expected_buttons:
                            fail(f'{label}: RSS dialog buttons {data["buttons"]} != {expected_buttons}')
                        if not data['lang'].startswith(lang):
                            fail(f'{label}: page language {data["lang"]} does not match {lang}')
                        page.locator('dialog.rss-panel[open] button').first.click()
                        page.wait_for_timeout(120)
                        status = page.locator('dialog.rss-panel[open] [role=status]').inner_text().strip()
                        if not status:
                            fail(f'{label}: RSS copy button left status empty')
                        page.keyboard.press('Escape')
                        page.wait_for_function("() => !document.querySelector('dialog.rss-panel[open]')")
                        focused = page.evaluate("() => document.activeElement === document.querySelector('.news-nav a[href$=\".xml\"]')")
                        if not focused:
                            fail(f'{label}: focus did not return to the RSS link after Escape')
                        rss_dialogs += 1
                    except Exception as exc:
                        fail(f'{label}: {str(exc).splitlines()[0][:180]}')
                    finally:
                        errors.extend(local_errors + external + failed + bad_status)
                        page.close()
                context.close()

                # Without JavaScript the RSS link must still reach the XML feed.
                context = browser.new_context(viewport={'width': 1366, 'height': 768},
                                              reduced_motion='reduce', java_script_enabled=False)
                for route, lang in RSS_PAGES.items():
                    label = f'{route}@nojs-rss'
                    page = context.new_page()
                    try:
                        response = page.goto(base + route, wait_until='load', timeout=30000)
                        if not response or response.status != 200:
                            fail(f'{label}: HTTP status {response.status if response else None}')
                            continue
                        link = page.locator('.news-nav a[href$=".xml"]').first
                        href = link.get_attribute('href') or ''
                        target = urljoin(base + route, href)
                        feed = page.request.get(target)
                        body = feed.text()
                        if feed.status != 200 or '<rss' not in body[:500]:
                            fail(f'{label}: direct RSS link failed: HTTP {feed.status}')
                        if page.locator('dialog.rss-panel').count() != 0:
                            fail(f'{label}: RSS dialog exists without JavaScript')
                    except Exception as exc:
                        fail(f'{label}: {str(exc).splitlines()[0][:180]}')
                    finally:
                        page.close()
                context.close()

                # No-JS index list for both search pages at all five widths.
                for width, height in WIDTHS:
                    context = browser.new_context(
                        viewport={'width': width, 'height': height},
                        device_scale_factor=1, reduced_motion='reduce', java_script_enabled=False)
                    for route in SEARCH_PATHS.values():
                        label = f'{route}@{width}@nojs'
                        page = context.new_page()
                        try:
                            response = page.goto(base + route, wait_until='load')
                            if not response or response.status != 200:
                                fail(f'{label}: HTTP status {response.status if response else None}')
                            fallback = page.locator('#search-fallback')
                            if not fallback.is_visible():
                                fail(f'{label}: no-JS fallback index not visible')
                            count = page.locator('#search-fallback article.search-index-entry').count()
                            if count != entries:
                                fail(f'{label}: no-JS index has {count} entries, expected {entries}')
                            if page.locator('#search-fallback .search-letter-nav a').count() < 10:
                                fail(f'{label}: no-JS jump links missing')
                            if page.evaluate('document.documentElement.scrollWidth > innerWidth + 1'):
                                fail(f'{label}: horizontal overflow without JavaScript')
                            nojs_pages += 1
                        except Exception as exc:
                            fail(f'{label}: {str(exc).splitlines()[0][:160]}')
                        finally:
                            page.close()
                    context.close()
                feed_context = browser.new_context(viewport={'width': 1366, 'height': 768}, reduced_motion='reduce')
                for name in FEEDS:
                    label = f'{name}@browser'
                    page = feed_context.new_page()
                    page.set_default_timeout(5000)
                    local_errors: list[str] = []
                    external: list[str] = []
                    failed: list[str] = []
                    bad_status: list[str] = []
                    attach(page, label, local_errors, external, failed, bad_status)
                    try:
                        response = page.goto(base + '/' + name, wait_until='load', timeout=15000)
                        if not response or response.status != 200:
                            fail(f'{label}: HTTP status {response.status if response else None}')
                            continue
                        channel = ET.parse(ROOT / name).getroot().find('channel')
                        items = channel.findall('item')
                        title = channel.findtext('title') or ''
                        item_title = items[0].findtext('title') or ''
                        item_link = items[0].findtext('link') or ''
                        item_desc = re.sub(r'<[^>]+>', '', items[0].findtext('description') or '')
                        text = page.evaluate("() => document.documentElement ? document.documentElement.textContent : ''")
                        for needle in (title, item_title, item_link, item_desc[:40]):
                            if needle and needle not in text:
                                fail(f'{label}: readable feed text missing {needle!r}')
                        if page.evaluate("() => document.querySelectorAll('item').length") != len(items):
                            fail(f'{label}: item count mismatch in browser')
                        hint = page.evaluate("() => { const el = document.querySelector('channel'); return el ? getComputedStyle(el, '::before').content : ''; }")
                        if 'RSS-Feed abonnieren' not in (hint or '') and 'Subscribe' not in (hint or ''):
                            fail(f'{label}: subscription hint not rendered')
                        if external or failed or bad_status:
                            fail(f'{label}: ' + '; '.join((external + failed + bad_status)[:2]))
                        feed_browser_checked += 1
                    except Exception as exc:
                        fail(f'{label}: {str(exc).splitlines()[0][:160]}')
                    finally:
                        page.close()
                feed_context.close()
                browser.close()
        finally:
            server.shutdown()
            server.server_close()

        summary.update({
            'browser_page_visits': visits,
            'gallery_dialog_opens': gallery_opens,
            'search_queries': search_queries,
            'nojs_search_pages': nojs_pages,
            'rss_dialogs_checked': rss_dialogs,
            'feed_browser_checked': feed_browser_checked,
        })

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    if errors:
        print(f'\nFAIL: {len(errors)} acceptance error(s):')
        for error in errors[:80]:
            print(' -', error)
        if len(errors) > 80:
            print(f' ... and {len(errors) - 80} more')
        return 1
    print('PASS: full portfolio acceptance (all DE/EN pages, 5 widths, links, images, galleries, '
          'menu, console/network, search hits/no hits, no-JS index, feeds, sitemap, legal, versions, changelog).')
    return 0


if __name__ == '__main__':
    sys.exit(run())
