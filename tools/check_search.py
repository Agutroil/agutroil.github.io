#!/usr/bin/env python3
"""Check the bilingual site search: static index, no-JS fallback, budgets and browser use."""
from __future__ import annotations

import argparse
from functools import partial
from hashlib import sha256
from html import unescape
import http.server
import json
import os
from pathlib import Path
import re
import sys
import threading
import time
from urllib.parse import urlsplit
from urllib.request import urlopen

from build_changelog import changelog_paths
from build_news import news_paths
from build_projects import projects_paths
from build_search import (FILTER_AREAS, FILTER_LANGUAGES, FILTER_LABELS, FILTER_TYPES, INDEX_PATH,
                          entry_area, entry_matches, entry_matches_filters, entry_type,
                          filter_counts, fold_text, terms_of)
from check_seo import PAIRS, file_for, is_english
from check_website import Document
from feed_preview_audit import FEED_PREVIEWS
from measurement_report import attach_measurement, write_report_files
from search_scope import load_scope
from site_assets import ROOT

try:
    from playwright.sync_api import sync_playwright
except ImportError:  # pragma: no cover - exercised only without Playwright
    sync_playwright = None

BASE = 'https://agutroil.github.io'
SEARCH_PAGES = {'de': '/suche/', 'en': '/en/search/'}
DE_TERMS = ['Faltora', 'Vorlagen', 'barrierefrei', 'Über', 'grosse', 'Update', 'Kontakt', 'DSGVO']
EN_TERMS = ['Faltora', 'templates', 'search', 'About', 'large', 'Update', 'contact', 'GDPR']
NORMALIZED_TERMS = ['uber', 'grosse', 'strasse']

# Ceilings are set just above the measured local build.
BUDGETS = {
    'index_max_bytes': load_scope()['budgetBytes'],
    'html_max_bytes': 280000,
    'page_max_bytes': 620000,
    'css_max_bytes': 10000,
    'hit_avg_ms': 80,
    'hit_max_ms': 250,
}

REQUIRED_PATHS = {
    '/', '/en/', '/projekte/', '/en/projects/', '/projekte/faltora/', '/en/projects/faltora/',
    '/projekte/agutroil/', '/en/projects/agutroil/', '/changelog/', '/en/changelog/',
    '/neuigkeiten/', '/en/news/', '/neuigkeiten/verlauf/', '/en/news/timeline/',
    '/impressum.html', '/datenschutz.html', '/legal-notice.html', '/privacy.html',
}


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        return


class Server:
    def __enter__(self):
        handler = partial(QuietHandler, directory=str(ROOT))
        self.httpd = http.server.ThreadingHTTPServer(('127.0.0.1', 0), handler)
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()
        return self

    def __exit__(self, *args):
        self.httpd.shutdown()
        self.httpd.server_close()


def browser_path() -> str | None:
    env = os.getenv('TEST_CHROME')
    if env:
        return env
    candidate = Path('/usr/bin/google-chrome')
    return str(candidate) if candidate.is_file() else None


def launch_chromium(pw):
    return pw.chromium.launch(executable_path=browser_path(), args=['--no-sandbox'])


def launch_firefox(pw):
    attempts = []
    if os.getenv('TEST_FIREFOX'):
        attempts.append({'executable_path': os.getenv('TEST_FIREFOX')})
    attempts.append({})
    system = next((candidate for candidate in ('/usr/bin/firefox', '/usr/bin/firefox-esr')
                   if Path(candidate).is_file()), None)
    if system:
        attempts.append({'executable_path': system})
    last_error = ''
    for options in attempts:
        try:
            return pw.firefox.launch(**options), None
        except Exception as exc:
            last_error = str(exc).splitlines()[0][:240]
    if system:
        return None, (f'Firefox unter {system} gefunden, aber Playwright konnte ihn nicht starten: {last_error}')
    return None, f'Kein Firefox verfügbar: {last_error}'


def page_file(path: str) -> Path:
    return ROOT / (path.lstrip('/') + 'index.html' if path.endswith('/') else path.lstrip('/'))


def static_audit() -> tuple[dict, list[str], dict]:
    errors: list[str] = []
    details: dict = {}
    index_path = ROOT / INDEX_PATH.lstrip('/')
    if not index_path.is_file():
        return details, ['search index is missing'], {}
    index_bytes = index_path.read_bytes()
    details['index_bytes'] = len(index_bytes)
    if len(index_bytes) > BUDGETS['index_max_bytes']:
        errors.append(f"index size {len(index_bytes)} > budget {BUDGETS['index_max_bytes']}")
    try:
        payload = json.loads(index_bytes)
    except ValueError as error:
        return details, [f'search index is not valid JSON: {error}'], {}
    if payload.get('schemaVersion') != 1:
        errors.append('search index schemaVersion must be 1')
    if payload.get('languages') != ['de', 'en']:
        errors.append('search index languages must be de and en')
    entries = payload.get('entries')
    if not isinstance(entries, list) or not entries:
        return details, ['search index has no entries'], {}
    details['entries'] = len(entries)
    required_keys = ('id', 'title', 'description', 'heading', 'excerpt', 'text',
                     'category', 'language', 'url', 'anchor')
    seen_urls: set[str] = set()
    seen_ids: set[str] = set()
    paths: set[str] = set()
    languages = {'de': 0, 'en': 0}
    docs_categories = {'Dokumentation', 'Documentation'}
    docs_found = {category: 0 for category in docs_categories}
    document_ids: dict[Path, set[str]] = {}
    for entry in entries:
        missing = [key for key in required_keys if not str(entry.get(key, '')).strip()]
        if missing:
            errors.append(f"entry missing fields {missing}: {entry.get('url', '?')}")
            continue
        if entry['language'] not in languages:
            errors.append(f"entry language invalid: {entry['language']}")
            continue
        languages[entry['language']] += 1
        if '#' not in entry['url']:
            errors.append(f"entry URL has no anchor: {entry['url']}")
            continue
        parsed = urlsplit(entry['url'])
        path = parsed.path or '/'
        paths.add(path)
        if parsed.fragment != entry['anchor']:
            errors.append(f"anchor mismatch: {entry['url']} vs {entry['anchor']}")
        if entry['url'] in seen_urls:
            errors.append(f"duplicate entry URL: {entry['url']}")
        seen_urls.add(entry['url'])
        if entry['id'] in seen_ids:
            errors.append(f"duplicate entry id: {entry['id']}")
        seen_ids.add(entry['id'])
        if path in ('/suche/', '/en/search/', '/404.html') or '404' == path.strip('/'):
            errors.append(f'index contains excluded page: {entry["url"]}')
        if entry['category'] in docs_categories:
            docs_found[entry['category']] += 1
        if parsed.netloc and parsed.netloc != 'agutroil.github.io':
            if parsed.netloc != 'github.com':
                errors.append(f"unexpected external index URL: {entry['url']}")
            continue
        target = page_file(path)
        if not target.is_file():
            errors.append(f"index URL target missing: {entry['url']}")
            continue
        if target not in document_ids:
            document_ids[target] = set(Document(target.read_text(encoding='utf-8')).ids)
        if entry['anchor'] not in document_ids[target]:
            errors.append(f"index anchor missing in target page: {entry['url']}")
    details['languages'] = languages
    details['docs_categories'] = docs_found
    retired_terms = ('nythara', 'drakthar', 'mythara', 'autoabenteuer', 'sonnental')
    retired_hits = {term: sum(1 for entry in entries if term in (entry['title'] + ' ' + entry['text']).casefold())
                    for term in retired_terms}
    details['retired_term_hits'] = retired_hits
    for term, count in retired_hits.items():
        if count:
            errors.append(f'search index still mentions retired project term {term}: {count}')
    public_pages = set(PAIRS) | {'/404.html', '/Nythara/'}
    for url in sorted(public_pages):
        page = file_for(url)
        if not page.is_file():
            continue
        text = page.read_text(encoding='utf-8').casefold()
        for term in retired_terms:
            if term in text:
                errors.append(f'{url}: retired project term {term} present')
    required = set(REQUIRED_PATHS) | set(news_paths()) | set(changelog_paths()) | set(projects_paths())
    missing_paths = sorted(path for path in required if path not in paths)
    if missing_paths:
        errors.append('index misses required pages: ' + ', '.join(missing_paths))
    for category, count in docs_found.items():
        if count:
            errors.append(f'index still has {count} documentation entries for {category}')
    if len(seen_urls) != len(entries):
        errors.append('search index contains duplicate URLs')

    counts = filter_counts(entries)
    details['filter_counts'] = counts
    subsets = lambda values: [tuple(value for index, value in enumerate(values) if mask & (1 << index))
                              for mask in range(1 << len(values))]
    combinations = 0
    for languages in subsets(FILTER_LANGUAGES):
        for areas in subsets(FILTER_AREAS):
            for types in subsets(FILTER_TYPES):
                expected_urls = {entry['url'] for entry in entries
                                 if entry_matches_filters(entry, languages, areas, types)}
                manual_urls = {entry['url'] for entry in entries
                               if (not languages or entry['language'] in languages)
                               and (not areas or entry_area(entry) in areas)
                               and (not types or entry_type(entry) in types)}
                if expected_urls != manual_urls:
                    errors.append(f'filter combination mismatch: {languages}/{areas}/{types}')
                combinations += 1
                if not expected_urls <= seen_urls:
                    errors.append('filter combination returned an unknown URL')
    details['filter_combinations'] = combinations

    # Normalization and word-prefix rules. Umlauts and ß fold to plain ASCII.
    if fold_text('Über') != 'uber' or fold_text('Große') != 'grosse' or fold_text('Straße') != 'strasse':
        errors.append('normalization does not fold Über/Große/Straße correctly')
    if terms_of('Über') != ['uber']:
        errors.append('query terms do not normalize Über to uber')
    for query, expected in (('uber', 'über'), ('grosse', 'große'), ('strasse', 'straße')):
        hits = [entry for entry in entries if entry_matches(entry, query)]
        if not hits:
            errors.append(f'normalized query {query!r} has no hits')
        elif not any(expected in (entry['text'] + ' ' + entry['title']).lower() for entry in hits):
            errors.append(f'normalized query {query!r} does not find {expected!r}')
    sample_mid = {'title': 'Faltora', 'heading': '', 'description': '', 'excerpt': '', 'text': 'Ein Beispiel mit Straße', 'category': ''}
    if not entry_matches(sample_mid, 'falt'):
        errors.append('word prefix query falt does not match Faltora')
    if entry_matches(sample_mid, 'ora'):
        errors.append('query ora must not match inside Faltora')
    if not entry_matches(sample_mid, 'strasse'):
        errors.append('query strasse does not match Straße')
    if entry_matches(sample_mid, 'strassestraße'):
        errors.append('whole word boundary check failed')

    for locale, language_terms in (('de', DE_TERMS), ('en', EN_TERMS)):
        for term in language_terms:
            if not any(entry_matches(entry, term) for entry in entries):
                errors.append(f'{locale} search term {term!r} has no index hits')

    # Search pages: static no-JS content, form, live region, anchors and weight.
    index_revision = sha256(index_bytes).hexdigest()[:10]
    css_path = ROOT / 'assets/search.min.css'
    if not css_path.is_file():
        errors.append('assets/search.min.css is missing')
    elif css_path.stat().st_size > BUDGETS['css_max_bytes']:
        errors.append(f"search CSS {css_path.stat().st_size} > budget {BUDGETS['css_max_bytes']}")
    if not (ROOT / 'assets/search.js').is_file():
        errors.append('assets/search.js is missing')
    for locale, path in SEARCH_PAGES.items():
        file = page_file(path)
        if not file.is_file():
            errors.append(f'search page missing: {path}')
            continue
        html = file.read_text(encoding='utf-8')
        details[f'{locale}_html_bytes'] = len(html.encode())
        if len(html.encode()) > BUDGETS['html_max_bytes']:
            errors.append(f"{path}: HTML {len(html.encode())} > budget {BUDGETS['html_max_bytes']}")
        document = Document(html)
        if document.headings.count(1) != 1:
            errors.append(f'{path}: expected one h1')
        form = re.search(r'<form\b[^>]*id="search-form"[^>]*>', html)
        if not form:
            errors.append(f'{path}: search form missing')
        else:
            tag = form.group(0)
            if not re.search(r'method="get"', tag):
                errors.append(f'{path}: search form must use GET')
            if f'action="{path}"' not in tag:
                errors.append(f'{path}: search form action must point to {path}')
            if f'data-index-url="{INDEX_PATH}?v={index_revision}"' not in tag:
                errors.append(f'{path}: search form index revision is stale')
        if not re.search(r'<input\b[^>]*id="search-input"[^>]*name="q"|<input\b[^>]*name="q"[^>]*id="search-input"', html):
            errors.append(f'{path}: search input with name q missing')
        if 'aria-live="polite"' not in html:
            errors.append(f'{path}: aria-live polite region missing')
        if 'id="search-progress"' not in html or '<progress' not in html:
            errors.append(f'{path}: progress element missing')
        if 'id="search-results"' not in html or 'id="search-empty"' not in html:
            errors.append(f'{path}: result or empty-message element missing')
        for letter in list('abcdefghijklmnopqrstuvwxyz') + ['ziffern']:
            target_id = f'buchstabe-{letter}' if letter != 'ziffern' else 'ziffern'
            if f'id="{target_id}"' not in html:
                errors.append(f'{path}: missing index anchor #{target_id}')
            if f'href="#{target_id}"' not in html:
                errors.append(f'{path}: missing index jump link #{target_id}')
        if f'href="{path}" aria-current="page"' not in html:
            errors.append(f'{path}: search page footer/header does not mark current search link')
        if 'id="search-fallback"' not in html:
            errors.append(f'{path}: no-JS fallback index missing')
        if 'id="search-filters"' not in html or '<details class="search-filters"' not in html:
            errors.append(f'{path}: filter details block missing')
        if 'id="filters-active"' not in html:
            errors.append(f'{path}: active filter counter missing')
        reset_match = re.search(r'<button\b[^>]*id="filters-reset"[^>]*>', html)
        if not reset_match or 'type="button"' not in reset_match.group(0) or 'disabled' not in reset_match.group(0):
            errors.append(f'{path}: reset button must be a disabled type=button control')
        for facet, values in (('lang', FILTER_LANGUAGES), ('area', FILTER_AREAS), ('type', FILTER_TYPES)):
            if f'<legend>' not in html:
                errors.append(f'{path}: filter legend missing')
            for value in values:
                input_id = f'filter-{facet}-{value}'
                pattern = (rf'<input type="checkbox" id="{input_id}" name="{facet}" '
                           rf'value="{value}" data-filter="{facet}" data-value="{value}"')
                if not re.search(pattern, html):
                    errors.append(f'{path}: filter checkbox {facet}:{value} is missing or incomplete')
                if f'for="{input_id}"' not in html:
                    errors.append(f'{path}: filter checkbox {facet}:{value} has no label')
                count_match = re.search(rf'data-count-for="{facet}:{value}">(\d+)<', html)
                if not count_match:
                    errors.append(f'{path}: count missing for filter {facet}:{value}')
                elif int(count_match.group(1)) != counts[facet][value]:
                    errors.append(f'{path}: count for {facet}:{value} is {count_match.group(1)}, '
                                  f'expected {counts[facet][value]}')
        noscript_match = re.search(r'<noscript>.*?</noscript>', html, re.S)
        required_noscript = (['/projekte/', '/changelog/', '/neuigkeiten/'] if locale == 'de'
                             else ['/en/projects/', '/en/changelog/', '/en/news/'])
        if not noscript_match:
            errors.append(f'{path}: noscript fallback missing')
        else:
            for href in required_noscript:
                if f'href="{href}"' not in noscript_match.group(0):
                    errors.append(f'{path}: noscript fallback misses link {href}')
        if 'aria-keyshortcuts=' not in html:
            errors.append(f'{path}: keyboard shortcuts are not declared')
        help_match = re.search(r'<details class="search-help" id="keyboard-help">.*?</details>', html, re.S)
        if not help_match:
            errors.append(f'{path}: keyboard help details block missing')
        else:
            help_html = help_match.group(0)
            help_summary = 'Tastatur' if locale == 'de' else 'Keyboard'
            help_tokens = (['Tastatur', '/', 'Strg', 'K', 'Esc', 'Pfeil unten', 'Pfeil oben', 'Enter',
                            'Fokus ins Suchfeld', 'Eingabe leeren und Vorschläge schließen',
                            'Treffer auswählen', 'Gewählten Treffer öffnen'] if locale == 'de'
                           else ['Keyboard', '/', 'Ctrl', 'K', 'Esc', 'Arrow down', 'Arrow up', 'Enter',
                                 'Focus the search field', 'Clear the input and close suggestions',
                                 'Choose a result', 'Open the selected result'])
            help_text = unescape(re.sub(r'<[^>]+>', ' ', help_html))
            if f'<summary>{help_summary}</summary>' not in help_html:
                errors.append(f'{path}: keyboard help summary must be {help_summary!r}')
            for token in help_tokens:
                if token not in help_text:
                    errors.append(f'{path}: keyboard help misses {token!r}')
            if '<details class="search-help" id="keyboard-help">' not in help_html:
                errors.append(f'{path}: keyboard help is not a native details block')
        for facet, values in (('lang', FILTER_LANGUAGES), ('area', FILTER_AREAS), ('type', FILTER_TYPES)):
            for value in values:
                input_id = f'filter-{facet}-{value}'
                label_match = re.search(rf'<label class="filter-option" for="{input_id}">.*?</label>', html, re.S)
                if not label_match:
                    errors.append(f'{path}: filter label {facet}:{value} missing')
                    continue
                label_html = label_match.group(0)
                for part in ('filter-label', 'filter-separator visually-hidden',
                             'filter-count-number', 'filter-count-unit visually-hidden'):
                    if part not in label_html:
                        errors.append(f'{path}: filter label {facet}:{value} misses {part!r}')
                count_value = counts[facet][value]
                unit = 'Treffer' if locale == 'de' else ('result' if count_value == 1 else 'results')
                expected_name = f'{FILTER_LABELS[locale][facet][value]}, {count_value} {unit}'
                if f'aria-label="{expected_name}"' not in label_html:
                    errors.append(f'{path}: filter {facet}:{value} accessible name is not {expected_name!r}')
        entry_count = len(re.findall(r'<article class="search-index-entry"', html))
        if entry_count != len(entries):
            errors.append(f'{path}: fallback has {entry_count} entries, expected {len(entries)}')
        for entry in entries:
            if f'id="eintrag-{entry["id"]}"' not in html:
                errors.append(f'{path}: fallback misses entry {entry["id"]}')
                break
        plain_text = re.sub(r'\s+', ' ', unescape(re.sub(r'<[^>]+>', ' ', html)))
        missing_text = [entry['url'] for entry in entries if entry['text'] not in plain_text]
        if missing_text:
            errors.append(f'{path}: fallback text missing for {missing_text[:3]}')
        for term in ('Faltora', 'Vorlagen' if locale == 'de' else 'templates',
                     'große' if locale == 'de' else 'large',
                     'Straße' if locale == 'de' else 'search',
                     'DSGVO' if locale == 'de' else 'GDPR'):
            if term not in plain_text:
                errors.append(f'{path}: no-JS fallback text misses {term!r}')

    # P-AW27-Nacharbeit: light pages must no longer load the legacy dark stylesheet,
    # and feed preview cards must not carry old dark inline colours.
    for path in ('/suche/', '/en/search/', '/changelog/', '/en/changelog/'):
        file = page_file(path)
        if file.is_file():
            html = file.read_text(encoding='utf-8')
            if '/assets/night.min.css' in html:
                errors.append(f'{path}: legacy night stylesheet is still loaded')
            if '/assets/base.min.css' not in html:
                errors.append(f'{path}: shared base stylesheet is missing')
    for _locale, preview_path, _xml_route, _section_route in FEED_PREVIEWS:
        file = page_file(preview_path)
        if not file.is_file():
            errors.append(f'{preview_path}: feed preview page missing')
            continue
        html = file.read_text(encoding='utf-8')
        if '/assets/night.min.css' in html:
            errors.append(f'{preview_path}: legacy night stylesheet is still loaded')
        for dark in ('#10172b', '#5a6c8c', '#080c1c', '#f6f7ff'):
            if dark in html.casefold():
                errors.append(f'{preview_path}: old dark colour {dark} still present')

    # Sitemap includes both search pages with language alternates.
    sitemap_text = (ROOT / 'sitemap.xml').read_text(encoding='utf-8')
    for path in SEARCH_PAGES.values():
        loc = BASE + path
        if loc not in sitemap_text:
            errors.append(f'sitemap misses {loc}')
        if f'hreflang="x-default" href="{BASE}/suche/"' not in sitemap_text:
            errors.append('sitemap misses search x-default alternate')
    # Every public page carries the search link in the footer, in its language.
    public_pages = set(PAIRS) | {'/404.html', '/Nythara/'}
    for url in sorted(public_pages):
        file = page_file(url)
        if not file.is_file():
            errors.append(f'public page missing for footer check: {url}')
            continue
        html = file.read_text(encoding='utf-8')
        footer_match = re.search(r'<footer class="site-footer".*?</footer>', html, re.S)
        expected = SEARCH_PAGES['en' if is_english(url) else 'de']
        if not footer_match:
            errors.append(f'{url}: shared footer missing')
        elif f'href="{expected}"' not in footer_match.group(0):
            errors.append(f'{url}: footer misses search link {expected}')
    return details, errors, {'index_revision': index_revision, 'entries': entries}


def _cdp_recorder(context, page):
    cdp = context.new_cdp_session(page)
    cdp.send('Network.enable')
    cdp.send('Network.setCacheDisabled', {'cacheDisabled': True})
    resources: dict[str, str] = {}
    sizes: dict[str, float] = {}

    def on_response(params):
        resources[params['requestId']] = params.get('response', {}).get('url', '')

    def on_finished(params):
        sizes[params['requestId']] = float(params.get('encodedDataLength', 0.0))

    cdp.on('Network.responseReceived', on_response)
    cdp.on('Network.loadingFinished', on_finished)

    def total_bytes() -> int:
        return int(round(sum(sizes.get(request_id, 0.0) for request_id, url in resources.items()
                             if url.startswith('http'))))
    return total_bytes


def _facet_counts(entries: list[dict], languages, areas, types, facet: str) -> dict[str, int]:
    filters = {'lang': languages, 'area': areas, 'type': types}
    values = {'lang': FILTER_LANGUAGES, 'area': FILTER_AREAS, 'type': FILTER_TYPES}[facet]
    skipped = dict(filters)
    skipped[facet] = ()
    counts = {}
    for value in values:
        count = 0
        for entry in entries:
            if not entry_matches_filters(entry, skipped['lang'], skipped['area'], skipped['type']):
                continue
            actual = (entry['language'] if facet == 'lang'
                      else entry_area(entry) if facet == 'area' else entry_type(entry))
            if actual == value:
                count += 1
        counts[value] = count
    return counts


def _aria_entry(element: str, snapshot: str) -> dict:
    first = next((line.strip()[2:] for line in snapshot.splitlines() if line.strip()), '')
    role_match = re.match(r'[^\s\":]+', first)
    role = role_match.group(0) if role_match else ''
    name_match = re.search(r'"([^"]*)"', first)
    name = name_match.group(1) if name_match else ''
    text_match = re.search(r':\s*(.+?)(?:\s+[+-])?$', first)
    label = name or (text_match.group(1).strip() if text_match else '')
    if not label:
        child_text = re.search(r'-\s*text:\s*(.+)', snapshot)
        if child_text:
            label = re.sub(r'\s*[+\u2212-]$', '', child_text.group(1)).strip()
    return {'element': element, 'role': role, 'name': name, 'label': label, 'snapshot': snapshot}


def filter_and_keyboard_audit(browser, base: str, locale: str, path: str,
                              entries: list[dict], expected_counts: dict,
                              exhaustive_checks: bool = True) -> tuple[dict, list[str]]:
    errors: list[str] = []
    details: dict = {'combinations_checked': 0, 'url_state': False, 'keyboard': False, 'accessibility': []}
    german = locale == 'de'
    context = browser.new_context(viewport={'width': 1366, 'height': 768},
                                  device_scale_factor=1, reduced_motion='reduce')
    page = context.new_page()
    local_console: list[str] = []
    local_page_errors: list[str] = []
    local_failed: list[str] = []
    local_external: list[str] = []
    page.on('console', lambda message: local_console.append(message.text)
            if message.type == 'error' else None)
    page.on('pageerror', lambda error: local_page_errors.append(str(error)))

    def on_request_failed(request):
        failure = request.failure or ''
        if 'ERR_ABORTED' not in failure:
            local_failed.append(request.url)
    page.on('requestfailed', on_request_failed)
    page.on('request', lambda request: local_external.append(request.url)
            if request.url.startswith('http') and not request.url.startswith(base) else None)
    page.add_init_script('window.__searchReady = (ms) => { window.__searchLoadMs = ms; };')

    def wait_ready():
        try:
            page.wait_for_function('() => window.__searchLoadMs !== undefined', timeout=15000)
        except Exception:
            errors.append(f'{path}: filter audit did not load the search index')

    def expected_for(query: str = '', languages=(), areas=(), types=()):
        return [entry for entry in entries
                if (not query or entry_matches(entry, query))
                and entry_matches_filters(entry, languages, areas, types)]

    def count_label(number: int) -> str:
        if german:
            return f'{number} Treffer'
        return f'{number} ' + ('result' if number == 1 else 'results')

    def all_label(number: int) -> str:
        return f'{number} Einträge' if german else f'{number} entries'

    def result_hrefs() -> list[str]:
        return page.evaluate("() => [...document.querySelectorAll('#search-results .search-result h3 a')]"
                             ".map(a => a.getAttribute('href'))")

    def assert_results(label: str, query: str = '', languages=(), areas=(), types=()):
        expected = expected_for(query, languages, areas, types)
        hrefs = result_hrefs()
        if sorted(hrefs) != sorted(entry['url'] for entry in expected):
            errors.append(f'{path}: {label}: result set mismatch ({len(hrefs)} shown, {len(expected)} expected)')
        active = bool(languages or areas or types)
        expected_status = count_label(len(expected)) if (query or active) else all_label(len(expected))
        status_text = page.locator('#search-status').inner_text().strip()
        if expected_status not in status_text:
            errors.append(f'{path}: {label}: status {status_text!r} misses {expected_status!r}')
        if expected:
            if page.locator('#search-results').is_hidden():
                errors.append(f'{path}: {label}: results hidden with matches')
            if page.locator('#search-empty').is_visible():
                errors.append(f'{path}: {label}: empty message visible with matches')
        else:
            if not page.locator('#search-results').is_hidden():
                errors.append(f'{path}: {label}: results visible without matches')
            if not page.locator('#search-empty').is_visible():
                errors.append(f'{path}: {label}: empty message missing')

    def check_counts(label: str, languages=(), areas=(), types=()):
        for facet in ('lang', 'area', 'type'):
            for value, count in _facet_counts(entries, languages, areas, types, facet).items():
                text = page.locator(f'[data-count-for="{facet}:{value}"]').inner_text().strip()
                if text != str(count):
                    errors.append(f'{path}: {label}: count {facet}:{value} is {text!r}, expected {count}')

    def open_filters():
        if page.locator('#search-filters').get_attribute('open') is None:
            page.locator('#search-filters summary').click()

    try:
        response = page.goto(base + path, wait_until='load', timeout=30000)
        if not response or response.status != 200:
            errors.append(f'{path}: filter audit HTTP status {response.status if response else None}')
        wait_ready()
        page.wait_for_timeout(100)
        open_filters()
        if not page.locator('#filter-lang-de').is_visible():
            errors.append(f'{path}: filter controls are not visible after opening the details block')
        boxes = page.locator('#search-filters input[type="checkbox"]')
        expected_boxes = len(FILTER_LANGUAGES) + len(FILTER_AREAS) + len(FILTER_TYPES)
        if boxes.count() != expected_boxes:
            errors.append(f'{path}: expected {expected_boxes} filter checkboxes, found {boxes.count()}')
        if page.locator('#search-filters label.filter-option').count() != boxes.count():
            errors.append(f'{path}: filter checkboxes and labels are not paired one-to-one')
        if page.locator('#filters-active').inner_text().strip() != ('0 aktiv' if german else '0 active'):
            errors.append(f'{path}: active filter counter is not zero at start')
        if not page.locator('#filters-reset').is_disabled():
            errors.append(f'{path}: reset button is enabled without active filters')
        assert_results('initial')
        check_counts('initial')
        accessibility: list[dict] = []
        accessibility.append(_aria_entry('Suchfeld', page.locator('#search-input').aria_snapshot()))
        status_initial_snapshot = page.locator('#search-status').aria_snapshot()
        accessibility.append(_aria_entry('Trefferansage ohne Suche', status_initial_snapshot))
        if 'status' not in status_initial_snapshot:
            errors.append(f'{path}: result announcement is not exposed as status: {status_initial_snapshot!r}')
        group_labels = ('Sprache', 'Bereich', 'Typ') if german else ('Language', 'Area', 'Type')
        for index, group_label in enumerate(group_labels):
            snapshot = page.locator('#search-filters fieldset').nth(index).aria_snapshot()
            accessibility.append(_aria_entry(f'Filtergruppe {group_label}', snapshot))
            if f'group "{group_label}"' not in snapshot:
                errors.append(f'{path}: filter group {group_label!r} missing from tree: {snapshot[:80]!r}')
        for facet, values in (('lang', FILTER_LANGUAGES), ('area', FILTER_AREAS), ('type', FILTER_TYPES)):
            for value in values:
                if expected_counts[facet][value] != _facet_counts(entries, (), (), (), facet)[value]:
                    errors.append(f'{path}: expected counts table disagrees for {facet}:{value}')
                snapshot = page.locator(f'#filter-{facet}-{value}').aria_snapshot()
                count_value = expected_counts[facet][value]
                unit = 'Treffer' if german else ('result' if count_value == 1 else 'results')
                expected_name = f'{FILTER_LABELS[locale][facet][value]}, {count_value} {unit}'
                accessibility.append(_aria_entry(f'Filter {FILTER_LABELS[locale][facet][value]}', snapshot))
                if f'checkbox "{expected_name}"' not in snapshot:
                    errors.append(f'{path}: checkbox {facet}:{value} accessible name is {snapshot!r}, expected {expected_name!r}')
                if page.get_by_role('checkbox', name=expected_name, exact=True).count() != 1:
                    errors.append(f'{path}: checkbox {facet}:{value} not found by role with name {expected_name!r}')

        help_summary = page.locator('#keyboard-help summary')
        help_title = 'Tastatur' if german else 'Keyboard'
        if help_summary.inner_text().strip() != help_title:
            errors.append(f'{path}: keyboard help summary is not {help_title!r}')
        help_closed_snapshot = page.locator('#keyboard-help').aria_snapshot()
        accessibility.append(_aria_entry('Tastaturhilfe geschlossen', help_closed_snapshot))
        if page.locator('#keyboard-help dl').is_visible():
            errors.append(f'{path}: keyboard help is open before activation')
        help_summary.focus()
        page.keyboard.press('Enter')
        page.wait_for_timeout(60)
        if page.locator('#keyboard-help').get_attribute('open') is None:
            errors.append(f'{path}: keyboard help did not open with Enter')
        if not page.locator('#keyboard-help dl').is_visible():
            errors.append(f'{path}: keyboard help content is not visible after opening')
        help_text = page.locator('#keyboard-help').inner_text()
        help_tokens = (['/', 'Strg', 'K', 'Esc', 'Pfeil unten', 'Pfeil oben', 'Enter',
                        'Fokus ins Suchfeld', 'Eingabe leeren und Vorschläge schließen',
                        'Treffer auswählen', 'Gewählten Treffer öffnen'] if german
                       else ['/', 'Ctrl', 'K', 'Esc', 'Arrow down', 'Arrow up', 'Enter',
                             'Focus the search field', 'Clear the input and close suggestions',
                             'Choose a result', 'Open the selected result'])
        for token in help_tokens:
            if token not in help_text:
                errors.append(f'{path}: keyboard help misses {token!r}')
        help_open_snapshot = page.locator('#keyboard-help').aria_snapshot()
        accessibility.append(_aria_entry('Tastaturhilfe geöffnet', help_open_snapshot))
        if 'definition:' not in help_open_snapshot:
            errors.append(f'{path}: opened keyboard help has no readable description entries')
        help_summary.focus()
        page.keyboard.press('Enter')
        page.wait_for_timeout(60)
        if page.locator('#keyboard-help').get_attribute('open') is not None:
            errors.append(f'{path}: keyboard help did not close with Enter')

        page.locator('#filter-lang-de').check()
        page.wait_for_timeout(50)
        if 'lang=de' not in page.url:
            errors.append(f'{path}: language filter is missing from the URL')
        if page.locator('#filters-active').inner_text().strip() != ('1 aktiv' if german else '1 active'):
            errors.append(f'{path}: active filter counter is wrong after one filter')
        if page.locator('#filters-reset').is_disabled():
            errors.append(f'{path}: reset button stays disabled with an active filter')
        assert_results('language filter', languages=('de',))
        check_counts('language filter', languages=('de',))

        page.locator('#filter-area-projects').check()
        page.wait_for_timeout(50)
        assert_results('language and area filter', languages=('de',), areas=('projects',))
        check_counts('language and area filter', languages=('de',), areas=('projects',))

        page.locator('#filter-type-page').check()
        page.wait_for_timeout(50)
        assert_results('language, area and type filter', languages=('de',), areas=('projects',), types=('page',))
        check_counts('language, area and type filter', languages=('de',), areas=('projects',), types=('page',))

        page.locator('#filters-reset').click()
        page.wait_for_timeout(50)
        if not page.locator('#filters-reset').is_disabled():
            errors.append(f'{path}: reset button stays enabled after reset')
        if page.locator('#filters-active').inner_text().strip() != ('0 aktiv' if german else '0 active'):
            errors.append(f'{path}: active filter counter is not zero after reset')
        if any(part in page.url for part in ('lang=', 'area=', 'type=')):
            errors.append(f'{path}: reset did not remove filter parameters from the URL')
        assert_results('reset')

        page.locator('#filter-lang-de').check()
        page.locator('#filter-lang-en').check()
        page.wait_for_timeout(50)
        assert_results('multi language filter', languages=('de', 'en'))
        if page.url.count('lang=') != 2:
            errors.append(f'{path}: multi language filter is not repeated in the URL')
        page.locator('#filter-area-projects').check()
        page.locator('#filter-area-changelog').check()
        page.wait_for_timeout(50)
        assert_results('multi area filter', languages=('de', 'en'), areas=('projects', 'changelog'))
        if 'area=projects' not in page.url or 'area=changelog' not in page.url:
            errors.append(f'{path}: multi area filter is incomplete in the URL')
        page.locator('#filter-type-version').check()
        page.locator('#filter-type-gallery').check()
        page.wait_for_timeout(50)
        assert_results('multi type filter', languages=('de', 'en'),
                       areas=('projects', 'changelog'), types=('version', 'gallery'))
        check_counts('multi filter', languages=('de', 'en'),
                     areas=('projects', 'changelog'), types=('version', 'gallery'))
        page.locator('#filters-reset').click()
        page.wait_for_timeout(50)
        assert_results('reset after multi filter')

        url_errors_start = len(errors)
        share_path = path + '?lang=en&area=changelog&type=version'
        page.goto(base + share_path, wait_until='load', timeout=30000)
        wait_ready()
        page.wait_for_timeout(80)
        if not page.locator('#filter-lang-en').is_checked() or not page.locator('#filter-area-changelog').is_checked() \
                or not page.locator('#filter-type-version').is_checked():
            errors.append(f'{path}: shared URL did not restore the checked filters')
        if page.locator('#filter-lang-de').is_checked() or page.locator('#filter-area-projects').is_checked():
            errors.append(f'{path}: shared URL restored filters that were not selected')
        assert_results('shared URL', languages=('en',), areas=('changelog',), types=('version',))
        if 'lang=en' not in page.url or 'area=changelog' not in page.url or 'type=version' not in page.url:
            errors.append(f'{path}: shared URL did not keep its parameters')
        page.reload(wait_until='load', timeout=30000)
        wait_ready()
        page.wait_for_timeout(80)
        if not page.locator('#filter-lang-en').is_checked() or not page.locator('#filter-area-changelog').is_checked() \
                or not page.locator('#filter-type-version').is_checked():
            errors.append(f'{path}: reload did not keep the checked filters')
        assert_results('reload with URL filters', languages=('en',), areas=('changelog',), types=('version',))

        page.goto(base + path, wait_until='load', timeout=30000)
        wait_ready()
        page.wait_for_timeout(80)
        open_filters()
        page.locator('#filter-lang-de').check()
        page.wait_for_timeout(50)
        page.locator('#filter-area-projects').check()
        page.wait_for_timeout(50)
        if 'lang=de' not in page.url or 'area=projects' not in page.url:
            errors.append(f'{path}: filter selections were not added to the URL before history navigation')
        page.go_back()
        page.wait_for_timeout(180)
        if urlsplit(page.url).path != path or 'lang=de' not in page.url or 'area=' in page.url:
            errors.append(f'{path}: browser back did not restore the previous filter URL: {page.url}')
        if not page.locator('#filter-lang-de').is_checked() or page.locator('#filter-area-projects').is_checked():
            errors.append(f'{path}: browser back did not restore the previous filter controls')
        assert_results('browser back one step', languages=('de',))
        page.go_back()
        page.wait_for_timeout(180)
        if urlsplit(page.url).path != path or urlsplit(page.url).query:
            errors.append(f'{path}: second browser back left the search page state: {page.url}')
        if page.locator('#filter-lang-de').is_checked():
            errors.append(f'{path}: second browser back did not clear the filter controls')
        assert_results('browser back to unfiltered search')
        details['url_state'] = len(errors) == url_errors_start

        page.goto(base + path, wait_until='load', timeout=30000)
        wait_ready()
        page.wait_for_timeout(80)
        payload = [{'u': entry['url'], 'l': entry['language'], 'a': entry_area(entry), 't': entry_type(entry)}
                   for entry in entries]
        exhaustive = page.evaluate("""([entries, runAll]) => {
            if (!runAll) {
                document.getElementById('filters-reset').click();
                return {checked: 0, failures: [], skipped: true};
            }
            const facets = {lang: ['de', 'en'], area: ['projects', 'changelog', 'news', 'pages'],
                            type: ['page', 'version', 'gallery']};
            const boxes = [...document.querySelectorAll('#search-filters input[type=checkbox][data-filter]')];
            const byKey = Object.fromEntries(boxes.map(b => [`${b.dataset.filter}:${b.dataset.value}`, b]));
            const subsets = (values) => {
                const out = [];
                for (let mask = 0; mask < (1 << values.length); mask += 1) {
                    out.push(values.filter((_, i) => mask & (1 << i)));
                }
                return out;
            };
            const results = document.getElementById('search-results');
            const status = document.getElementById('search-status');
            const german = document.documentElement.lang === 'de';
            const failures = [];
            let checked = 0;
            for (const lang of subsets(facets.lang)) {
                for (const area of subsets(facets.area)) {
                    for (const type of subsets(facets.type)) {
                        const wanted = {lang, area, type};
                        for (const facet of Object.keys(facets)) {
                            for (const value of facets[facet]) {
                                const box = byKey[`${facet}:${value}`];
                                const want = wanted[facet].includes(value);
                                if (box.checked !== want) {
                                    box.checked = want;
                                    box.dispatchEvent(new Event('change', {bubbles: true}));
                                }
                            }
                        }
                        const expected = entries.filter(entry =>
                            (!lang.length || lang.includes(entry.l))
                            && (!area.length || area.includes(entry.a))
                            && (!type.length || type.includes(entry.t)));
                        const expectedUrls = new Set(expected.map(entry => entry.u));
                        const links = [...results.querySelectorAll('.search-result h3 a')];
                        const hrefs = links.map(link => link.getAttribute('href'));
                        const active = lang.length + area.length + type.length;
                        const expectedStatus = active
                            ? (german ? `${expected.length} Treffer` : `${expected.length} ${expected.length === 1 ? 'result' : 'results'}`)
                            : (german ? `${entries.length} Einträge` : `${entries.length} entries`);
                        const ok = hrefs.length === expected.length
                            && new Set(hrefs).size === hrefs.length
                            && hrefs.every(href => expectedUrls.has(href))
                            && (expected.length === 0) === results.hidden
                            && !results.hidden === (expected.length > 0)
                            && status.textContent.includes(expectedStatus);
                        if (!ok) {
                            failures.push({lang, area, type, expected: expected.length, shown: hrefs.length,
                                           hidden: results.hidden, status: status.textContent});
                            if (failures.length >= 5) return {checked, failures};
                        }
                        checked += 1;
                    }
                }
            }
            document.getElementById('filters-reset').click();
            return {checked, failures};
        }""", [payload, exhaustive_checks])
        expected_combinations = ((1 << len(FILTER_LANGUAGES)) * (1 << len(FILTER_AREAS))
                                 * (1 << len(FILTER_TYPES)))
        details['combinations_checked'] = exhaustive['checked']
        if exhaustive_checks:
            if exhaustive['checked'] != expected_combinations:
                errors.append(f'{path}: checked {exhaustive["checked"]} filter combinations, expected {expected_combinations}')
            if exhaustive['failures']:
                errors.append(f'{path}: filter combinations failed: {exhaustive["failures"][:2]}')
        else:
            details['exhaustive_skipped'] = True

        keyboard_errors_start = len(errors)
        page.goto(base + path, wait_until='load', timeout=30000)
        wait_ready()
        page.wait_for_timeout(80)
        page.evaluate("() => { if (document.activeElement) document.activeElement.blur(); }")
        page.keyboard.press('/')
        if page.evaluate('document.activeElement && document.activeElement.id') != 'search-input':
            errors.append(f'{path}: / did not focus the search field')
        page.locator('#search-input').fill('abc')
        page.wait_for_timeout(50)
        page.keyboard.press('/')
        page.wait_for_timeout(50)
        if page.locator('#search-input').input_value() != 'abc/':
            errors.append(f'{path}: / was intercepted while typing in the search field')
        page.locator('#search-input').fill('')
        page.evaluate("() => { if (document.activeElement) document.activeElement.blur(); }")
        page.keyboard.press('Control+K')
        if page.evaluate('document.activeElement && document.activeElement.id') != 'search-input':
            errors.append(f'{path}: Ctrl+K did not focus the search field')
        page.keyboard.type('Faltora')
        page.wait_for_timeout(100)
        typed_expected = expected_for('Faltora')
        if page.locator('#search-results .search-result').count() <= 0:
            errors.append(f'{path}: typing Faltora produced no results in the filter audit')
        typed_status = page.locator('#search-status').inner_text().strip()
        if count_label(len(typed_expected)) not in typed_status:
            errors.append(f'{path}: typed query announcement is {typed_status!r}, expected {count_label(len(typed_expected))!r}')
        accessibility.append(_aria_entry('Trefferansage mit Suche', page.locator('#search-status').aria_snapshot()))
        page.keyboard.press('Escape')
        page.wait_for_timeout(100)
        if page.locator('#search-input').input_value() != '':
            errors.append(f'{path}: Escape did not clear the input in the filter audit')
        if 'q=' in page.url:
            errors.append(f'{path}: Escape did not remove q from the URL in the filter audit')
        if not page.locator('#search-results').is_hidden():
            errors.append(f'{path}: Escape did not close suggestions')

        page.goto(base + path + '?area=changelog&type=version', wait_until='load', timeout=30000)
        wait_ready()
        page.wait_for_timeout(80)
        links = page.evaluate("() => [...document.querySelectorAll('#search-results .search-result h3 a')]"
                              ".slice(0, 2).map(a => a.getAttribute('href'))")
        if len(links) < 2:
            errors.append(f'{path}: fewer than two keyboard-selectable results')
        else:
            page.locator('#search-input').focus()
            page.keyboard.press('ArrowDown')
            first = page.evaluate("() => document.activeElement && document.activeElement.tagName === 'A' ? document.activeElement.getAttribute('href') : ''")
            if first != links[0]:
                errors.append(f'{path}: ArrowDown did not focus the first result')
            page.keyboard.press('ArrowDown')
            second = page.evaluate("() => document.activeElement && document.activeElement.tagName === 'A' ? document.activeElement.getAttribute('href') : ''")
            if second != links[1]:
                errors.append(f'{path}: second ArrowDown did not focus the second result')
            page.keyboard.press('ArrowUp')
            back = page.evaluate("() => document.activeElement && document.activeElement.tagName === 'A' ? document.activeElement.getAttribute('href') : ''")
            if back != links[0]:
                errors.append(f'{path}: ArrowUp did not return to the first result')
            page.keyboard.press('Enter')
            reached = False
            try:
                page.wait_for_url(lambda url: (lambda parsed: parsed.path
                                              + (('?' + parsed.query) if parsed.query else '')
                                              + (('#' + parsed.fragment) if parsed.fragment else ''))(urlsplit(url))
                                  == links[0], timeout=8000)
                reached = True
            except Exception:
                reached = False
            if not reached:
                errors.append(f'{path}: Enter did not open the selected result {links[0]!r}')
        details['keyboard'] = len(errors) == keyboard_errors_start
        details['accessibility'] = accessibility
    finally:
        if local_console:
            errors.append(f'{path}: filter audit console errors: {local_console[:3]}')
        if local_page_errors:
            errors.append(f'{path}: filter audit page errors: {local_page_errors[:3]}')
        if local_failed:
            errors.append(f'{path}: filter audit failed requests: {local_failed[:3]}')
        if local_external:
            errors.append(f'{path}: filter audit external requests: {local_external[:3]}')
        context.close()
    return details, errors


def firefox_mobile_filter_audit(browser, base: str, locale: str, path: str,
                                entries: list[dict]) -> list[str]:
    errors: list[str] = []
    context = browser.new_context(viewport={'width': 390, 'height': 844},
                                  device_scale_factor=1, reduced_motion='reduce')
    page = context.new_page()
    page_errors: list[str] = []
    page.on('pageerror', lambda error: page_errors.append(str(error)))
    page.add_init_script('window.__searchReady = (ms) => { window.__searchLoadMs = ms; };')
    try:
        response = page.goto(base + path, wait_until='load', timeout=30000)
        if not response or response.status != 200:
            errors.append(f'{path} Firefox (390px): HTTP status {response.status if response else None}')
        try:
            page.wait_for_function('() => window.__searchLoadMs !== undefined', timeout=15000)
        except Exception:
            errors.append(f'{path} Firefox (390px): search index did not finish loading')
            return errors
        page.wait_for_timeout(60)
        if page.locator('#search-filters').get_attribute('open') is not None:
            errors.append(f'{path} Firefox (390px): filter details starts open')
        page.locator('#search-filters summary').click()
        page.wait_for_timeout(60)
        if not page.locator('#filter-lang-de').is_visible():
            errors.append(f'{path} Firefox (390px): mobile filter details did not open')
        small = page.evaluate("""() => [...document.querySelectorAll(
            '#search-filters input, #search-filters button, #search-filters summary, #search-filters label, #keyboard-help summary'
        )].filter(el => {
            if (el.hidden || !el.getClientRects().length) return false;
            const s = getComputedStyle(el);
            if (s.visibility === 'hidden' || s.display === 'none') return false;
            const r = el.getBoundingClientRect();
            return r.width > 0 && r.height > 0 && (r.width < 43.5 || r.height < 43.5);
        }).map(el => ({tag: el.tagName, w: Math.round(el.getBoundingClientRect().width),
                       h: Math.round(el.getBoundingClientRect().height)}))""")
        if small:
            errors.append(f'{path} Firefox (390px): targets below 44px: {small[:4]}')
        if page.evaluate('document.documentElement.scrollWidth > innerWidth + 1'):
            errors.append(f'{path} Firefox (390px): horizontal overflow with open filters')
        page.locator('#filter-lang-de').check()
        page.wait_for_timeout(80)
        if page.locator('#search-results .search-result').count() <= 0:
            errors.append(f'{path} Firefox (390px): filter produced no results')
        status_text = page.locator('#search-status').inner_text().strip()
        german_count = sum(1 for entry in entries if entry['language'] == 'de')
        expected_status = f'{german_count} Treffer' if locale == 'de' else f'{german_count} results'
        if expected_status not in status_text:
            errors.append(f'{path} Firefox (390px): status {status_text!r} misses {expected_status!r}')
        if 'lang=de' not in page.url:
            errors.append(f'{path} Firefox (390px): filter was not written to the URL')
        page.locator('#search-input').fill('Faltora')
        page.wait_for_timeout(100)
        if page.locator('#search-results .search-result').count() <= 0:
            errors.append(f'{path} Firefox (390px): query produced no results')
        page.keyboard.press('Escape')
        page.wait_for_timeout(80)
        if page.locator('#search-input').input_value() != '':
            errors.append(f'{path} Firefox (390px): Escape did not clear the query')
        if page.evaluate('document.documentElement.scrollWidth > innerWidth + 1'):
            errors.append(f'{path} Firefox (390px): horizontal overflow after filtering')
    finally:
        if page_errors:
            errors.extend(f'{path} Firefox (390px): page error: {error}' for error in page_errors[:3])
        context.close()
    return errors


def firefox_audit(port: int, entries: list[dict], expected_counts: dict) -> tuple[dict, list[str]]:
    details: dict = {'engine': 'firefox', 'status': 'unverified', 'version': None,
                     'exitcode': None, 'locales': {}}
    errors: list[str] = []
    if sync_playwright is None:
        details['reason'] = 'Playwright is not installed'
        return details, errors
    base = f'http://127.0.0.1:{port}'
    with sync_playwright() as pw:
        browser, reason = launch_firefox(pw)
        if browser is None:
            details['reason'] = reason
            return details, errors
        details['version'] = browser.version
        try:
            for locale, path in SEARCH_PAGES.items():
                filter_details, filter_errors = filter_and_keyboard_audit(
                    browser, base, locale, path, entries, expected_counts, exhaustive_checks=False)
                mobile_errors = firefox_mobile_filter_audit(browser, base, locale, path, entries)
                locale_errors = filter_errors + mobile_errors
                details['locales'][locale] = {
                    'filter_checks': {key: value for key, value in filter_details.items()
                                      if key != 'accessibility'},
                    'accessibility': filter_details.get('accessibility', []),
                    'exitcode': 0 if not locale_errors else 1,
                }
                errors.extend(locale_errors)
            light_details, light_errors = light_surface_audit(browser, base, 'firefox')
            details['light_surface'] = light_details
            errors.extend(light_errors)
            details['status'] = 'passed' if not errors else 'failed'
            details['exitcode'] = 0 if not errors else 1
        finally:
            browser.close()
    return details, errors


def live_audit() -> tuple[dict, list[str], int]:
    details: dict = {'base': BASE, 'status': 'failed', 'exitcode': 1, 'index': {}, 'probes': {}, 'browsers': {}}
    errors: list[str] = []
    try:
        with urlopen(BASE + INDEX_PATH, timeout=30) as response:
            raw = response.read()
            status = getattr(response, 'status', 200)
    except Exception as exc:
        errors.append(f'live index could not be loaded: {exc}')
        return details, errors, 1
    try:
        payload = json.loads(raw)
    except ValueError as exc:
        errors.append(f'live index is not valid JSON: {exc}')
        return details, errors, 1
    entries = payload.get('entries', [])
    try:
        release = json.loads((ROOT / 'tools/faltora-freigabe.json').read_text(encoding='utf-8'))
        major, minor, _patch = (int(part) for part in release['abgenommen_bis'].split('.'))
        forbidden_probe = f'{major}.{minor + 1:02d}'  # one minor step above the approved Faltora ceiling
    except (OSError, ValueError, KeyError) as exc:
        errors.append(f'approved Faltora ceiling could not be read: {exc}')
        return details, errors, 1
    raw_text = raw.decode('utf-8', errors='ignore')
    details['index'] = {'status': status, 'bytes': len(raw), 'entries': len(entries),
                        'portfolioVersion': payload.get('portfolioVersion'),
                        'forbidden_probe_count': raw_text.count(forbidden_probe)}
    if status != 200:
        errors.append(f'live index HTTP status {status}')
    if not entries:
        errors.append('live index has no entries')
        return details, errors, 1
    details['probes'] = {term: sum(1 for entry in entries if entry_matches(entry, term))
                         for term in ('Faltora', 'Vorlagen', 'templates', 'Webspace-Schutz')}
    details['probes']['forbidden_probe'] = sum(1 for entry in entries
                                               if entry_matches(entry, forbidden_probe))
    if details['index']['forbidden_probe_count'] or details['probes']['forbidden_probe']:
        errors.append('live index contains content above the approved ceiling')
    if details['probes']['Webspace-Schutz'] < 1:
        errors.append('live index misses the Webspace-Schutz probe')
    expected_counts = filter_counts(entries)
    with sync_playwright() as pw:
        try:
            browser = launch_chromium(pw)
            browsers = [('chromium', browser)]
        except Exception as exc:
            errors.append(f'live Chromium could not start: {str(exc).splitlines()[0][:200]}')
            browsers = []
        firefox, reason = launch_firefox(pw)
        if firefox is not None:
            browsers.append(('firefox', firefox))
        else:
            details['firefox'] = {'status': 'unverified', 'reason': reason}
        for engine, browser in browsers:
            start_errors = len(errors)
            engine_details = {'version': browser.version, 'locales': {}, 'exitcode': 0}
            try:
                for locale, path in SEARCH_PAGES.items():
                    filter_details, filter_errors = filter_and_keyboard_audit(
                        browser, BASE, locale, path, entries, expected_counts,
                        exhaustive_checks=(engine != 'firefox'))
                    engine_details['locales'][locale] = filter_details
                    errors.extend(filter_errors)
                light_details, light_errors = light_surface_audit(browser, engine, BASE)
                engine_details['light_surface'] = light_details
                errors.extend(light_errors)
            finally:
                browser.close()
            engine_details['exitcode'] = 0 if len(errors) == start_errors else 1
            details['browsers'][engine] = engine_details
    details['status'] = 'passed' if not errors else 'failed'
    details['exitcode'] = 0 if not errors else 1
    return details, errors, details['exitcode']



def _parse_css_color(value: str) -> tuple[int, int, int, float]:
    match = re.search(r'rgba?\(([^)]+)\)', value or '')
    if not match:
        return (0, 0, 0, 0.0)
    parts = [part for part in re.split(r'[ ,/]+', match.group(1).strip()) if part]
    numbers = [float(part) for part in parts[:4]]
    while len(numbers) < 3:
        numbers.append(0.0)
    alpha = numbers[3] if len(numbers) > 3 else 1.0
    return (int(round(numbers[0])), int(round(numbers[1])), int(round(numbers[2])), alpha)


def _relative_luminance(rgb: tuple[int, int, int]) -> float:
    channels = []
    for value in rgb:
        channel = value / 255
        channels.append(channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4)
    return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]


def _contrast_ratio(foreground: str, background: str) -> tuple[float, str, str]:
    fg = _parse_css_color(foreground)
    bg = _parse_css_color(background)
    blended = tuple(int(round(fg[i] * fg[3] + bg[i] * (1 - fg[3]))) for i in range(3))
    first = _relative_luminance(blended)
    second = _relative_luminance((bg[0], bg[1], bg[2]))
    lighter, darker = max(first, second), min(first, second)
    ratio = (lighter + 0.05) / (darker + 0.05)
    return ratio, f'rgb({blended[0]}, {blended[1]}, {blended[2]})', background


_LIGHT_SURFACE_HELPERS = r"""
const parseColor = (value) => {
  const match = String(value || '').match(/rgba?\(([^)]+)\)/);
  if (!match) return [0, 0, 0, 0];
  const parts = match[1].split(/[ ,/]+/).filter(Boolean).map(Number);
  return [parts[0] || 0, parts[1] || 0, parts[2] || 0, parts.length > 3 ? parts[3] : 1];
};
const rgbString = (parts) => `rgb(${parts[0]}, ${parts[1]}, ${parts[2]})`;
const effectiveBackground = (element) => {
  for (let node = element; node; node = node.parentElement) {
    const color = parseColor(getComputedStyle(node).backgroundColor);
    if (color[3] >= 0.99) return rgbString(color);
  }
  return 'rgb(255, 255, 255)';
};
const measureElement = (element) => {
  if (!element) return null;
  const style = getComputedStyle(element);
  return {
    color: style.color,
    background: effectiveBackground(element),
    backgroundImage: style.backgroundImage,
    display: style.display,
    position: style.position,
    padding: style.padding,
    width: Math.round(element.getBoundingClientRect().width * 100) / 100,
    height: Math.round(element.getBoundingClientRect().height * 100) / 100,
  };
};
const pseudoContent = (element) => ({
  before: getComputedStyle(element, '::before').content,
  after: getComputedStyle(element, '::after').content,
});
const contentBoxWidth = (element) => {
  const rect = element.getBoundingClientRect();
  const style = getComputedStyle(element);
  return Math.round((rect.width - parseFloat(style.borderLeftWidth) - parseFloat(style.borderRightWidth)
    - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight)) * 100) / 100;
};
"""


def light_surface_audit(browser, base: str, engine: str) -> tuple[dict, list[str]]:
    """Measure the P-AW27-Nacharbeit surfaces in real browser pages."""
    errors: list[str] = []
    details: dict = {'engine': engine, 'browser_version': browser.version, 'search': {}, 'changelog': {},
                     'feeds': {}}

    def check_contrast(label: str, sample: dict | None, minimum: float = 4.5) -> float | None:
        if not sample:
            errors.append(f'{engine}:{label}: element missing')
            return None
        ratio, fg, bg = _contrast_ratio(sample['color'], sample['background'])
        if ratio < minimum:
            errors.append(f'{engine}:{label}: contrast {ratio:.2f}:1 < {minimum}:1 '
                          f'({fg} on {bg}, raw {sample["color"]} on {sample["background"]})')
        return round(ratio, 2)

    for locale, path in SEARCH_PAGES.items():
        for width, height in ((1600, 900), (390, 844)):
            label = f'{path}@{width}x{height}'
            context = browser.new_context(viewport={'width': width, 'height': height},
                                          device_scale_factor=1, reduced_motion='reduce')
            page = context.new_page()
            page.add_init_script('window.__searchReady = (ms) => { window.__searchLoadMs = ms; };')
            response = page.goto(base + path, wait_until='load', timeout=30000)
            if not response or response.status != 200:
                errors.append(f'{engine}:{label}: HTTP status {response.status if response else None}')
                context.close()
                continue
            try:
                page.wait_for_function('() => window.__searchLoadMs !== undefined', timeout=15000)
            except Exception:
                errors.append(f'{engine}:{label}: search index did not finish loading')
                context.close()
                continue
            page.wait_for_timeout(80)
            data = page.evaluate("""() => {
                """ + _LIGHT_SURFACE_HELPERS + r"""
                const form = document.getElementById('search-form');
                const filters = document.getElementById('search-filters');
                const help = document.getElementById('keyboard-help');
                const filterSummary = filters.querySelector('summary');
                const helpSummary = help.querySelector('summary');
                const reset = document.getElementById('filters-reset');
                const submit = document.getElementById('search-submit');
                const closedPseudo = {
                    filters: pseudoContent(filterSummary),
                    help: pseudoContent(helpSummary),
                };
                filters.open = true;
                help.open = true;
                const formWidth = contentBoxWidth(form);
                const control = (name, element, parent) => {
                    const info = measureElement(element);
                    const expected = contentBoxWidth(parent);
                    return {
                        name,
                        tag: element.tagName.toLowerCase(),
                        ...info,
                        expected_width: expected,
                        full_width: Math.abs(info.width - expected) <= 1.0,
                        pseudo: pseudoContent(element),
                    };
                };
                const controls = [
                    control('search-submit', submit, document.querySelector('.search-field')),
                    control('filters-reset', reset, document.querySelector('.filter-groups')),
                    control('filters-summary', filterSummary, filters),
                    control('help-summary', helpSummary, help),
                ];
                const textElements = {
                    lead: document.querySelector('.search-page .lead'),
                    hint: document.getElementById('search-hint'),
                    active: document.getElementById('filters-active'),
                    option: document.querySelector('.filter-option'),
                    count: document.querySelector('.filter-count'),
                };
                const textSamples = {};
                for (const [name, element] of Object.entries(textElements)) {
                    textSamples[name] = measureElement(element);
                }
                const optionHeights = [...document.querySelectorAll('.filter-option')]
                    .map(element => Math.round(element.getBoundingClientRect().height * 100) / 100);
                return {
                    form_width: formWidth,
                    filters: {
                        ...measureElement(filters),
                        expected_width: formWidth,
                        full_width: Math.abs(measureElement(filters).width - formWidth) <= 1.0,
                    },
                    help: {
                        ...measureElement(help),
                        expected_width: formWidth,
                        full_width: Math.abs(measureElement(help).width - formWidth) <= 1.0,
                    },
                    controls,
                    closed_pseudo: closedPseudo,
                    open_pseudo: {
                        filters: pseudoContent(filterSummary),
                        help: pseudoContent(helpSummary),
                    },
                    text_samples: textSamples,
                    option_heights: optionHeights,
                };
            }""")
            row = {'viewport': f'{width}x{height}', **data, 'contrasts': {}}
            # Filter row and help row must span the form content width and be light.
            for name in ('filters', 'help'):
                item = data[name]
                if not item['full_width']:
                    errors.append(f'{engine}:{label}: {name} width {item["width"]} != form content width '
                                  f'{item["expected_width"]}')
                if item['backgroundImage'] != 'none':
                    errors.append(f'{engine}:{label}: {name} has background image {item["backgroundImage"]}')
                bg_parts = _parse_css_color(item['background'])
                if _relative_luminance(bg_parts[:3]) < 0.75:
                    errors.append(f'{engine}:{label}: {name} background is not light: {item["background"]}')
            if data['form_width'] <= 0:
                errors.append(f'{engine}:{label}: search form content width is {data["form_width"]}')
            for control in data['controls']:
                cname = control['name']
                if not control['full_width']:
                    errors.append(f'{engine}:{label}: {cname} width {control["width"]} != container content '
                                  f'width {control["expected_width"]}')
                if control['height'] < 44:
                    errors.append(f'{engine}:{label}: {cname} height {control["height"]} < 44')
                if control['backgroundImage'] != 'none':
                    errors.append(f'{engine}:{label}: {cname} has background image {control["backgroundImage"]}')
                for pseudo_name, content in {**data['closed_pseudo'][cname.split('-')[0] if cname.endswith('-summary') else 'filters'],
                                             **control['pseudo']}.items():
                    if content not in ('none', 'normal', '""'):
                        errors.append(f'{engine}:{label}: {cname} shows pseudo-element {pseudo_name} content {content!r}')
                row['contrasts'][cname] = check_contrast(f'{label}:{cname}', control)
            # Explicitly check the closed/open pseudo contents of both summaries.
            for position, group in (('closed', data['closed_pseudo']), ('open', data['open_pseudo'])):
                for which, pseudo in group.items():
                    for side, content in pseudo.items():
                        if content not in ('none', 'normal', '""'):
                            errors.append(f'{engine}:{label}: {which} summary {position} shows {side} content '
                                          f'{content!r} from a leaked stylesheet')
            for name, sample in data['text_samples'].items():
                row['contrasts'][name] = check_contrast(f'{label}:{name}', sample)
            if data['option_heights']:
                if min(data['option_heights']) < 44:
                    errors.append(f'{engine}:{label}: filter option height {min(data["option_heights"])} < 44')
            details['search'][f'{locale}@{width}'] = row
            context.close()

    # Changelog: the remaining +/- belongs to changelog.css, not to night.css.
    for path in ('/changelog/', '/en/changelog/'):
        for width, height in ((1600, 900), (390, 844)):
            label = f'{path}@{width}x{height}'
            context = browser.new_context(viewport={'width': width, 'height': height},
                                          device_scale_factor=1, reduced_motion='reduce')
            page = context.new_page()
            response = page.goto(base + path, wait_until='load', timeout=30000)
            if not response or response.status != 200:
                errors.append(f'{engine}:{label}: HTTP status {response.status if response else None}')
                context.close()
                continue
            data = page.evaluate("""() => {
                """ + _LIGHT_SURFACE_HELPERS + r"""
                const detailsElement = document.querySelector('.changelog-details');
                const summary = detailsElement.querySelector('summary');
                detailsElement.open = false;
                const closed = pseudoContent(summary);
                const closedInfo = measureElement(summary);
                detailsElement.open = true;
                const open = pseudoContent(summary);
                const openInfo = measureElement(summary);
                return {
                    details: measureElement(detailsElement),
                    summary_closed: { ...closedInfo, pseudo: closed },
                    summary_open: { ...openInfo, pseudo: open },
                    stylesheets: [...document.styleSheets].map(sheet => sheet.href || ''),
                };
            }""")
            if any('/assets/night.min.css' in href for href in data['stylesheets']):
                errors.append(f'{engine}:{label}: night.css is loaded on the changelog')
            if data['details']['backgroundImage'] != 'none':
                errors.append(f'{engine}:{label}: changelog details background image {data["details"]["backgroundImage"]}')
            for state in ('summary_closed', 'summary_open'):
                info = data[state]
                if info['position'] != 'static':
                    errors.append(f'{engine}:{label}: {state} position {info["position"]} != static (night leak)')
                if info['pseudo']['before'] not in ('none', 'normal', '""'):
                    errors.append(f'{engine}:{label}: {state} has unexpected ::before {info["pseudo"]["before"]!r}')
            if data['summary_closed']['pseudo']['after'] != '"+"':
                errors.append(f'{engine}:{label}: changelog closed marker {data["summary_closed"]["pseudo"]["after"]!r} != "+"')
            if data['summary_open']['pseudo']['after'] != '"−"':
                errors.append(f'{engine}:{label}: changelog open marker {data["summary_open"]["pseudo"]["after"]!r} != "−"')
            details['changelog'][f'{path}@{width}'] = data
            context.close()

    # Feed previews: light cards and at least 4.5:1 contrast for all required text fields.
    for _locale, route, _xml_route, _section_route in FEED_PREVIEWS:
        route_details: dict = {}
        for width, height in ((1600, 900), (390, 844)):
            label = f'{route}@{width}x{height}'
            context = browser.new_context(viewport={'width': width, 'height': height},
                                          device_scale_factor=1, reduced_motion='reduce')
            page = context.new_page()
            response = page.goto(base + route, wait_until='load', timeout=30000)
            if not response or response.status != 200:
                errors.append(f'{engine}:{label}: HTTP status {response.status if response else None}')
                context.close()
                continue
            data = page.evaluate("""() => {
                """ + _LIGHT_SURFACE_HELPERS + r"""
                const samples = {};
                const record = (field, element) => {
                    if (!element) return;
                    const measured = measureElement(element);
                    if (!measured) return;
                    const key = `${measured.color}|${measured.background}`;
                    const list = samples[field] = samples[field] || [];
                    if (!list.some(item => item.key === key)) {
                        list.push({ key, color: measured.color, background: measured.background,
                                    backgroundImage: measured.backgroundImage });
                    }
                };
                const entries = [...document.querySelectorAll('.feed-entry')];
                for (const entry of entries) {
                    record('title', entry.querySelector('h3 a') || entry.querySelector('h3'));
                    const paragraphs = [...entry.querySelectorAll('p')];
                    record('text', paragraphs.find(p => !p.classList.contains('news-meta')
                        && !p.querySelector('a.news-more')));
                    record('date', entry.querySelector('time'));
                }
                record('feed_address_heading', document.getElementById('feed-address-title'));
                record('feed_address_text', document.querySelector('.feed-address p'));
                record('feed_address_code', document.querySelector('.feed-address code'));
                const firstEntry = entries[0];
                const address = document.querySelector('.feed-address');
                return {
                    entries: entries.length,
                    entry_card: measureElement(firstEntry),
                    address_card: measureElement(address),
                    samples,
                };
            }""")
            row = {'viewport': f'{width}x{height}', **data, 'contrasts': {}}
            if data['entries'] < 3:
                errors.append(f'{engine}:{label}: only {data["entries"]} feed entries')
            for card_name in ('entry_card', 'address_card'):
                card = data[card_name]
                if not card:
                    errors.append(f'{engine}:{label}: {card_name} missing')
                    continue
                if card['backgroundImage'] != 'none':
                    errors.append(f'{engine}:{label}: {card_name} has background image {card["backgroundImage"]}')
                parts = _parse_css_color(card['background'])
                if _relative_luminance(parts[:3]) < 0.75:
                    errors.append(f'{engine}:{label}: {card_name} background is not light: {card["background"]}')
            for field in ('title', 'text', 'date', 'feed_address_heading', 'feed_address_text', 'feed_address_code'):
                samples = data['samples'].get(field) or []
                if not samples:
                    errors.append(f'{engine}:{label}: no samples for {field}')
                    continue
                ratios = []
                for sample in samples:
                    ratio, fg, bg = _contrast_ratio(sample['color'], sample['background'])
                    ratios.append(round(ratio, 2))
                    if ratio < 4.5:
                        errors.append(f'{engine}:{label}: {field} contrast {ratio:.2f}:1 < 4.5:1 '
                                      f'({fg} on {bg}, raw {sample["color"]} on {sample["background"]})')
                row['contrasts'][field] = {'min': min(ratios), 'samples': ratios,
                                           'pairs': [{'color': sample['color'], 'background': sample['background']}
                                                     for sample in samples]}
            route_details[f'{width}x{height}'] = row
            context.close()
        details['feeds'][route] = route_details
    return details, errors


def browser_audit(port: int, entries: list[dict]) -> tuple[dict, list[str]]:
    errors: list[str] = []
    details: dict = {'budgets': BUDGETS}
    filter_checks: dict = {}
    expected_counts = filter_counts(entries)
    if sync_playwright is None:
        return details, ['Playwright is not installed']
    base = f'http://127.0.0.1:{port}'
    hit_times: list[dict] = []
    weights: dict[str, int] = {}
    console_errors: list[str] = []
    page_errors: list[str] = []
    failed_requests: list[str] = []
    external_requests: list[str] = []

    with sync_playwright() as pw:
        browser = launch_chromium(pw)
        engine_version = browser.version
        try:
            for locale, path in SEARCH_PAGES.items():
                terms = DE_TERMS if locale == 'de' else EN_TERMS
                filter_details, filter_errors = filter_and_keyboard_audit(
                    browser, base, locale, path, entries, expected_counts)
                filter_checks[locale] = filter_details
                errors.extend(filter_errors)
                for width, height in ((1366, 768), (390, 844)):
                    context = browser.new_context(viewport={'width': width, 'height': height},
                                                  device_scale_factor=1, reduced_motion='reduce')
                    page = context.new_page()
                    local_console: list[str] = []
                    local_page_errors: list[str] = []
                    local_failed: list[str] = []
                    local_external: list[str] = []
                    page.on('console', lambda message, out=local_console: out.append(message.text)
                            if message.type == 'error' else None)
                    page.on('pageerror', lambda error, out=local_page_errors: out.append(str(error)))
                    def on_request_failed(request, out=local_failed):
                        failure = request.failure or ''
                        if 'ERR_ABORTED' not in failure:
                            out.append(request.url)
                    page.on('requestfailed', on_request_failed)
                    page.on('request', lambda request, out=local_external: out.append(request.url)
                            if request.url.startswith('http') and not request.url.startswith(base) else None)
                    total_bytes = _cdp_recorder(context, page)
                    page.add_init_script('window.__searchReady = (ms) => { window.__searchLoadMs = ms; };')
                    response = page.goto(base + path, wait_until='load', timeout=30000)
                    if not response or response.status != 200:
                        errors.append(f'{path} ({width}px): HTTP status {response.status if response else None}')
                        continue
                    try:
                        page.wait_for_function('() => window.__searchLoadMs !== undefined', timeout=15000)
                    except Exception:
                        errors.append(f'{path} ({width}px): search index did not finish loading')
                        context.close()
                        continue
                    page.wait_for_load_state('networkidle', timeout=5000)
                    page.wait_for_timeout(150)
                    weights[f'{path}@{width}'] = total_bytes()
                    if page.evaluate('document.documentElement.scrollWidth > innerWidth + 1'):
                        errors.append(f'{path} ({width}px): horizontal overflow')
                    if page.evaluate('document.body.scrollWidth > innerWidth + 1'):
                        errors.append(f'{path} ({width}px): body horizontal overflow')
                    if page.locator('#search-progress').get_attribute('value') in (None, '0'):
                        # Progress is read from the DOM property, not a static attribute.
                        if page.evaluate("document.getElementById('search-progress').value") < 100:
                            errors.append(f'{path} ({width}px): progress did not reach 100')
                    if page.locator('[aria-live="polite"]').count() < 1:
                        errors.append(f'{path} ({width}px): live region missing')
                    if page.locator('#search-fallback').is_visible():
                        errors.append(f'{path} ({width}px): fallback index remained visible with JavaScript')
                    small_targets = page.evaluate("""() => [...document.querySelectorAll(
                        'a[href], button, summary, input:not([type=hidden]), select, textarea')].filter(el => {
                        if (el.hidden || !el.getClientRects().length) return false;
                        const s = getComputedStyle(el);
                        if (s.visibility === 'hidden' || s.display === 'none') return false;
                        const r = el.getBoundingClientRect();
                        return r.width > 0 && r.height > 0 && (r.width < 43.5 || r.height < 43.5);
                    }).map(el => ({tag: el.tagName, text: (el.textContent || el.getAttribute('aria-label') || '').trim().slice(0, 30),
                                   w: Math.round(el.getBoundingClientRect().width), h: Math.round(el.getBoundingClientRect().height)}))""")
                    if small_targets:
                        errors.append(f'{path} ({width}px): targets below 44px: {small_targets[:5]}')

                    if width == 1366:
                        for term in terms + NORMALIZED_TERMS:
                            samples: list[float] = []
                            result = None
                            for _ in range(3):
                                result = page.evaluate("""(term) => {
                                    const input = document.getElementById('search-input');
                                    const results = document.getElementById('search-results');
                                    const status = document.getElementById('search-status');
                                    const empty = document.getElementById('search-empty');
                                    const t0 = performance.now();
                                    input.value = term;
                                    input.dispatchEvent(new Event('input', {bubbles: true}));
                                    const ms = performance.now() - t0;
                                    const marks = [...results.querySelectorAll('mark')].map(mark => mark.textContent);
                                    return {
                                        ms,
                                        items: results.querySelectorAll('.search-result').length,
                                        marks,
                                        status: status.textContent,
                                        emptyVisible: !empty.hidden,
                                        query: new URLSearchParams(location.search).get('q'),
                                    };
                                }""", term)
                                samples.append(round(result['ms'], 2))
                            median_ms = sorted(samples)[1]
                            worst_ms = max(samples)
                            hit_times.append({'locale': locale, 'term': term, 'samples': samples,
                                              'median_ms': median_ms, 'worst_ms': worst_ms, **result})
                            folded = fold_text(term)
                            if result['items'] <= 0:
                                errors.append(f'{path}: term {term!r} returned no results')
                            elif not any(fold_text(mark).startswith(folded) for mark in result['marks']):
                                errors.append(f'{path}: term {term!r} has no highlighted match in results')
                            if result['emptyVisible']:
                                errors.append(f'{path}: term {term!r} shows empty message with results')
                            if result['query'] != term:
                                errors.append(f'{path}: term {term!r} was not written to the URL')
                            if str(result['items']) not in result['status']:
                                errors.append(f'{path}: count is missing for term {term!r}')
                            if median_ms > BUDGETS['hit_max_ms']:
                                errors.append(f"{path}: term {term!r} median {median_ms:.1f} ms > budget {BUDGETS['hit_max_ms']}")

                        # URL parameter is read on load and preserved in the URL.
                        page.goto(base + path + '?q=' + ('Faltora' if locale == 'de' else 'Faltora'),
                                  wait_until='load', timeout=30000)
                        page.wait_for_function('() => window.__searchLoadMs !== undefined', timeout=15000)
                        if page.locator('#search-input').input_value() != 'Faltora':
                            errors.append(f'{path}: ?q= value was not copied into the search field')
                        if page.locator('#search-results .search-result').count() <= 0:
                            errors.append(f'{path}: ?q=Faltora produced no results')
                        if page.locator('#search-results mark').count() <= 0:
                            errors.append(f'{path}: ?q=Faltora has no highlighted matches')
                        if 'q=Faltora' not in page.url:
                            errors.append(f'{path}: ?q=Faltora was not kept in the URL')

                        # Keyboard typing, Enter, Escape and the button.
                        page.locator('#search-input').fill('')
                        page.locator('#search-input').focus()
                        page.keyboard.type('Faltora', delay=15)
                        page.wait_for_timeout(80)
                        if page.locator('#search-results .search-result').count() <= 0:
                            errors.append(f'{path}: typing produced no immediate results')
                        page.keyboard.press('Enter')
                        page.wait_for_timeout(50)
                        if 'q=Faltora' not in page.url:
                            errors.append(f'{path}: Enter did not submit the query')
                        page.keyboard.press('Escape')
                        page.wait_for_timeout(80)
                        if page.locator('#search-input').input_value() != '':
                            errors.append(f'{path}: Escape did not clear the search field')
                        if 'q=' in page.url:
                            errors.append(f'{path}: Escape did not remove q from the URL')
                        page.locator('#search-input').fill('Vorlagen' if locale == 'de' else 'templates')
                        page.locator('#search-submit').click()
                        page.wait_for_timeout(80)
                        if page.locator('#search-results .search-result').count() <= 0:
                            errors.append(f'{path}: search button produced no results')
                        if page.locator('#menu-toggle').is_visible():
                            page.locator('#menu-toggle').press('Enter')
                        page.locator('#search-input').fill('xyzzykeinbegriff')
                        page.wait_for_timeout(120)
                        if not page.locator('#search-empty').is_visible():
                            errors.append(f'{path}: no-results message is not visible for a nonsense query')
                        empty_text = page.locator('#search-empty').inner_text()
                        if ('Keine Treffer' if locale == 'de' else 'No results') not in empty_text:
                            errors.append(f'{path}: no-results message is not clear: {empty_text!r}')
                        if page.locator('#search-status').inner_text().strip() != ('0 Treffer' if locale == 'de' else '0 results'):
                            errors.append(f'{path}: status does not show zero results')
                        aria_live = page.locator('#search-status').get_attribute('aria-live')
                        if aria_live != 'polite':
                            errors.append(f'{path}: status is not an aria-live polite region')

                    else:
                        # Mobile: check a query with results and overflow too.
                        page.locator('#search-input').fill('Faltora')
                        page.wait_for_timeout(120)
                        if page.locator('#search-results .search-result').count() <= 0:
                            errors.append(f'{path} (390px): search results missing')
                        if page.evaluate('document.documentElement.scrollWidth > innerWidth + 1'):
                            errors.append(f'{path} (390px): overflow after results appeared')
                        # Mobile filters stay collapsible, open with a tap and keep 44px targets.
                        page.locator('#search-filters summary').click()
                        page.wait_for_timeout(60)
                        if not page.locator('#filter-lang-de').is_visible():
                            errors.append(f'{path} (390px): mobile filter details did not open')
                        filter_small = page.evaluate("""() => [...document.querySelectorAll(
                            '#search-filters input, #search-filters button, #search-filters summary, #search-filters label'
                        )].filter(el => {
                            if (el.hidden || !el.getClientRects().length) return false;
                            const s = getComputedStyle(el);
                            if (s.visibility === 'hidden' || s.display === 'none') return false;
                            const r = el.getBoundingClientRect();
                            return r.width > 0 && r.height > 0 && (r.width < 43.5 || r.height < 43.5);
                        }).map(el => ({tag: el.tagName, w: Math.round(el.getBoundingClientRect().width),
                                       h: Math.round(el.getBoundingClientRect().height)}))""")
                        if filter_small:
                            errors.append(f'{path} (390px): filter targets below 44px: {filter_small[:4]}')
                        page.locator('#filter-lang-de').check()
                        page.wait_for_timeout(60)
                        if page.locator('#search-results .search-result').count() <= 0:
                            errors.append(f'{path} (390px): filter produced no results')
                        if 'lang=de' not in page.url:
                            errors.append(f'{path} (390px): filter was not written to the URL')
                        if page.evaluate('document.documentElement.scrollWidth > innerWidth + 1'):
                            errors.append(f'{path} (390px): overflow with open filters')

                    console_errors.extend(local_console)
                    page_errors.extend(local_page_errors)
                    failed_requests.extend(local_failed)
                    external_requests.extend(local_external)
                    context.close()

                    # No-JavaScript fallback in a fresh context at this viewport.
                    nojs = browser.new_context(viewport={'width': width, 'height': height},
                                               java_script_enabled=False, reduced_motion='reduce')
                    nojs_page = nojs.new_page()
                    nojs_console: list[str] = []
                    nojs_page.on('console', lambda message, out=nojs_console: out.append(message.text)
                                 if message.type == 'error' else None)
                    response = nojs_page.goto(base + path, wait_until='load', timeout=30000)
                    if not response or response.status != 200:
                        errors.append(f'{path} no-JS ({width}px): HTTP status {response.status if response else None}')
                    else:
                        if not nojs_page.locator('#search-fallback').is_visible():
                            errors.append(f'{path} no-JS ({width}px): fallback index is not visible')
                        if nojs_page.locator('#search-results').is_visible():
                            errors.append(f'{path} no-JS ({width}px): JS result area should stay hidden')
                        if nojs_page.locator('#search-form').get_attribute('method') != 'get':
                            errors.append(f'{path} no-JS ({width}px): form is not GET')
                        if nojs_page.locator('#search-input').get_attribute('name') != 'q':
                            errors.append(f'{path} no-JS ({width}px): input is not named q')
                        for letter in list('abcdefghijklmnopqrstuvwxyz') + ['ziffern']:
                            anchor = f'buchstabe-{letter}' if letter != 'ziffern' else 'ziffern'
                            if nojs_page.locator(f'#{anchor}').count() != 1:
                                errors.append(f'{path} no-JS ({width}px): anchor #{anchor} missing')
                            if nojs_page.locator(f'.search-letter-nav a[href="#{anchor}"]').count() != 1:
                                errors.append(f'{path} no-JS ({width}px): jump link #{anchor} missing')
                        if not nojs_page.locator('.search-noscript').is_visible():
                            errors.append(f'{path} no-JS ({width}px): noscript area links are not visible')
                        required_noscript = (['/projekte/', '/changelog/', '/neuigkeiten/'] if locale == 'de'
                                             else ['/en/projects/', '/en/changelog/', '/en/news/'])
                        for href in required_noscript:
                            if nojs_page.locator(f'.search-noscript-links a[href="{href}"]').count() != 1:
                                errors.append(f'{path} no-JS ({width}px): noscript link {href} missing')
                        fallback_text = nojs_page.locator('#search-fallback').inner_text()
                        for term in ('Faltora', 'Vorlagen' if locale == 'de' else 'templates',
                                     'große' if locale == 'de' else 'search',
                                     'Straße' if locale == 'de' else 'large',
                                     'DSGVO' if locale == 'de' else 'GDPR'):
                            if term not in fallback_text:
                                errors.append(f'{path} no-JS ({width}px): index text misses {term!r}')
                        if nojs_page.evaluate('document.documentElement.scrollWidth > innerWidth + 1'):
                            errors.append(f'{path} no-JS ({width}px): horizontal overflow')
                        # Jump to the F anchor and submit the GET form.
                        nojs_page.locator('.search-letter-nav a[href="#buchstabe-f"]').click()
                        nojs_page.wait_for_timeout(80)
                        if not nojs_page.url.endswith('#buchstabe-f'):
                            errors.append(f'{path} no-JS ({width}px): jump link did not set the anchor')
                        nojs_page.locator('#search-input').fill('Faltora')
                        nojs_page.locator('#search-submit').click()
                        nojs_page.wait_for_load_state('load', timeout=15000)
                        if 'q=Faltora' not in nojs_page.url:
                            errors.append(f'{path} no-JS ({width}px): GET form did not submit q')
                        if not nojs_page.locator('#search-fallback').is_visible():
                            errors.append(f'{path} no-JS ({width}px): fallback not visible after GET submit')
                    if nojs_console:
                        console_errors.extend(nojs_console)
                    nojs.close()
            light_details, light_errors = light_surface_audit(browser, base, 'chromium')
            details['light_surface'] = light_details
            errors.extend(light_errors)
        finally:
            browser.close()

    medians = [row['median_ms'] for row in hit_times]
    worst_row = max(hit_times, key=lambda row: row['worst_ms']) if hit_times else None
    details.update({
        'engine': 'chromium',
        'engine_version': engine_version,
        'weights': weights,
        'console_errors': console_errors,
        'page_errors': page_errors,
        'failed_requests': failed_requests,
        'external_requests': external_requests,
        'hit_times': hit_times,
        'hit_samples': sum(len(row['samples']) for row in hit_times),
        'hit_max_ms': round(max(medians, default=0.0), 2),
        'hit_avg_ms': round(sum(medians) / len(medians), 2) if medians else 0.0,
        'hit_worst_ms': round(worst_row['worst_ms'], 2) if worst_row else 0.0,
        'hit_worst_term': f"{worst_row['locale']}:{worst_row['term']}" if worst_row else None,
        'hit_queries': len(hit_times),
        'filter_checks': filter_checks,
    })
    if console_errors:
        errors.append(f'console errors: {console_errors[:3]}')
    if page_errors:
        errors.append(f'page errors: {page_errors[:3]}')
    if failed_requests:
        errors.append(f'failed requests: {failed_requests[:3]}')
    if external_requests:
        errors.append(f'external requests: {external_requests[:3]}')
    if hit_times and details['hit_avg_ms'] > BUDGETS['hit_avg_ms']:
        errors.append(f"average median hit time {details['hit_avg_ms']} ms > budget {BUDGETS['hit_avg_ms']}")
    if hit_times and details['hit_max_ms'] > BUDGETS['hit_max_ms']:
        errors.append(f"maximum median hit time {details['hit_max_ms']} ms > budget {BUDGETS['hit_max_ms']}")
    for key, value in weights.items():
        if value > BUDGETS['page_max_bytes']:
            errors.append(f'{key}: page weight {value} > budget {BUDGETS["page_max_bytes"]}')
    return details, errors


def build_search_measurements(hit_times: list[dict], browser_name: str,
                              browser_version: str | None) -> list[dict]:
    by_key = {(row.get('locale'), row.get('term')): row for row in hit_times}
    limit = BUDGETS['hit_max_ms']
    rows: list[dict] = []
    for locale, path in SEARCH_PAGES.items():
        terms = DE_TERMS if locale == 'de' else EN_TERMS
        for term in terms + NORMALIZED_TERMS:
            row = by_key.get((locale, term))
            samples = row.get('samples') if row else None
            if row and samples:
                median = row.get('median_ms')
                best = min(samples)
                worst = max(samples)
                count = len(samples)
                result = None if median is None else ('pass' if median <= limit else 'fail')
            else:
                median = best = worst = count = result = None
            rows.append({
                'browser': browser_name,
                'browserVersion': browser_version,
                'profile': None,
                'locale': locale,
                'route': path,
                'term': term,
                'metric': 'search_ms',
                'median': median,
                'best': best,
                'worst': worst,
                'count': count,
                'limit': limit,
                'result': result,
            })
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--json', '--report', dest='json', type=Path, help='write a JSON measurement report')
    parser.add_argument('--html', type=Path, help='write a readable HTML overview (default next to JSON)')
    parser.add_argument('--static-only', action='store_true', help='skip Playwright browser checks')
    parser.add_argument('--skip-firefox', action='store_true', help='skip the separate Firefox run')
    parser.add_argument('--live', action='store_true', help='audit the live site in Chromium and Firefox')
    args = parser.parse_args()
    if args.live:
        live_details, live_errors, live_exit = live_audit()
        report = {'mode': 'live', 'live': live_details, 'errors': live_errors}
        if args.json or args.html:
            browsers = [{'name': name, 'version': item.get('version')}
                        for name, item in live_details.get('browsers', {}).items()]
            if live_details.get('firefox', {}).get('status') == 'unverified' \
                    and not any(item['name'] == 'firefox' for item in browsers):
                browsers.append({'name': 'firefox', 'version': None})
            chromium_version = live_details.get('browsers', {}).get('chromium', {}).get('version')
            attach_measurement(report, 'check_search.py', browsers,
                               build_search_measurements([], 'chromium', chromium_version))
            write_report_files(report, args.json, args.html)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        if live_errors:
            print('\n'.join('FEHLER: ' + error for error in live_errors))
            return live_exit
        print('Live-Suchprüfung bestanden.')
        return 0
    static_details, static_errors, context = static_audit()
    errors = list(static_errors)
    report = {'budgets': BUDGETS, 'static': static_details, 'errors': errors}
    entries = context.get('entries', [])
    if not args.static_only:
        if static_errors and not static_details:
            errors.extend(['browser checks skipped because static index failed'])
            report['firefox'] = {'status': 'unverified', 'reason': 'static index failed', 'exitcode': None}
        else:
            with Server() as server:
                browser_details, browser_errors = browser_audit(server.port, entries)
                report['browser'] = browser_details
                errors.extend(browser_errors)
                if args.skip_firefox:
                    report['firefox'] = {'status': 'unverified', 'reason': '--skip-firefox',
                                         'exitcode': None}
                else:
                    firefox_details, firefox_errors = firefox_audit(
                        server.port, entries, filter_counts(entries))
                    report['firefox'] = firefox_details
                    errors.extend(firefox_errors)
    report['entry_count'] = len(entries)
    report['errors'] = errors
    if args.json or args.html:
        browsers = []
        if report.get('browser', {}).get('engine_version'):
            browsers.append({'name': 'chromium', 'version': report['browser']['engine_version']})
        firefox = report.get('firefox') or {}
        if firefox.get('version') or firefox.get('status') == 'unverified':
            browsers.append({'name': 'firefox', 'version': firefox.get('version')})
        hit_times = report.get('browser', {}).get('hit_times', [])
        attach_measurement(
            report, 'check_search.py', browsers,
            build_search_measurements(hit_times, 'chromium', report.get('browser', {}).get('engine_version')))
        write_report_files(report, args.json, args.html)
    print(json.dumps({
        'budgets': BUDGETS,
        'static': static_details,
        'browser': {key: value for key, value in report.get('browser', {}).items()
                    if key not in {'hit_times', 'budgets'}},
        'firefox': report.get('firefox'),
        'errors': errors,
    }, ensure_ascii=False, indent=2))
    if errors:
        print('\n'.join('FEHLER: ' + error for error in errors))
        return 1
    print('Suchprüfung bestanden.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
