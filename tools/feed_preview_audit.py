"""Browser verification of the static HTML feed preview pages.

Run inside check_acceptance.py, once with Chromium and once with Firefox.
Each feed and language is checked for title, entry content, entry links,
XML parity, auto-discovery, readable no-JS state, keyboard focus and the
390x844 layout. The checks use real browser pages, not only HTTP requests.
"""
from __future__ import annotations

from email.utils import parsedate_to_datetime
import os
from pathlib import Path
import re
import xml.etree.ElementTree as ET
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent
BASE = 'https://agutroil.github.io'
FEED_PREVIEWS = (
    ('de', '/projekte/feed/', '/projekte/feed.xml', '/projekte/'),
    ('en', '/en/projects/feed/', '/en/projects/feed.xml', '/en/projects/'),
    ('de', '/neuigkeiten/feed/', '/neuigkeiten/feed.xml', '/neuigkeiten/'),
    ('en', '/en/news/feed/', '/en/news/feed.xml', '/en/news/'),
    ('de', '/changelog/feed/', '/changelog/changelog.xml', '/changelog/'),
    ('en', '/en/changelog/feed/', '/en/changelog/changelog.xml', '/en/changelog/'),
)


def launch_firefox(pw):
    """Start Firefox from Playwright or a local system Firefox."""
    options = {'headless': True}
    if os.getenv('TEST_FIREFOX'):
        options['executable_path'] = os.getenv('TEST_FIREFOX')
    try:
        return pw.firefox.launch(**options), None
    except Exception as first:
        if 'executable_path' not in options:
            for candidate in ('/usr/bin/firefox', '/usr/bin/firefox-esr'):
                if Path(candidate).exists():
                    try:
                        return pw.firefox.launch(headless=True, executable_path=candidate), None
                    except Exception:
                        continue
        return None, str(first).splitlines()[0]


def _route(ref: str) -> str:
    parts = urlsplit(ref)
    route = parts.path
    if parts.query:
        route += '?' + parts.query
    if parts.fragment:
        route += '#' + parts.fragment
    return route


def _attach(page, label: str, fail):
    def on_console(message):
        if message.type == 'error':
            fail(f'{label}: console error: {message.text[:180]}')

    def on_pageerror(error):
        fail(f'{label}: page error: {error}')

    def on_request(request):
        if request.url.startswith(('http://', 'https://')) and not request.url.startswith(BASE) \
                and not request.url.startswith('http://127.0.0.1:'):
            fail(f'{label}: external request: {request.url}')

    def on_requestfailed(request):
        failure = request.failure or ''
        if 'ERR_ABORTED' not in failure:
            fail(f'{label}: request failed: {request.url} ({failure})')

    def on_response(response):
        if response.status >= 400:
            fail(f'{label}: HTTP {response.status}: {response.url}')

    page.on('console', on_console)
    page.on('pageerror', on_pageerror)
    page.on('request', on_request)
    page.on('requestfailed', on_requestfailed)
    page.on('response', on_response)


def _alternates(html: str) -> list[str]:
    found = []
    for tag in re.findall(r'<link\b[^>]*>', html, re.I):
        attrs = dict(re.findall(r'([a-zA-Z:-]+)\s*=\s*"([^"]*)"', tag))
        if attrs.get('rel') == 'alternate' and attrs.get('type') == 'application/rss+xml':
            found.append(attrs.get('href', ''))
    return found


def audit_browser_feed_previews(browser, engine: str, base: str, fail) -> dict:
    stats = {
        'engine': engine,
        'browser_version': browser.version,
        'preview_routes': 0,
        'entries_checked': 0,
        'xml_feeds_valid': 0,
        'alternate_checks': 0,
        'links_checked': 0,
        'keyboard_links_checked': 0,
        'nojs_pages': 0,
        'mobile_pages': 0,
    }
    context = browser.new_context(viewport={'width': 1366, 'height': 768},
                                  device_scale_factor=1, reduced_motion='reduce')
    for locale, route, xml_route, section_route in FEED_PREVIEWS:
        label = f'{engine}:{route}'
        page = context.new_page()
        page.set_default_timeout(8000)
        _attach(page, label, fail)
        try:
            response = page.goto(base + route, wait_until='load', timeout=30000)
            if not response or response.status != 200:
                fail(f'{label}: HTTP status {response.status if response else None}')
                continue
            xml_file = ROOT / xml_route.lstrip('/')
            try:
                root = ET.parse(xml_file).getroot()
                channel = root.find('channel')
                if root.tag != 'rss' or channel is None:
                    fail(f'{label}: XML feed is not valid RSS')
                    continue
                items = channel.findall('item')
                channel_title = channel.findtext('title') or ''
                channel_description = channel.findtext('description') or ''
                if len(items) < 3:
                    fail(f'{label}: XML feed has only {len(items)} entries, expected at least 3')
                stats['xml_feeds_valid'] += 1
            except (ET.ParseError, OSError) as exc:
                fail(f'{label}: XML parser failed: {exc}')
                continue
            expected = []
            for item in items:
                try:
                    published = parsedate_to_datetime(item.findtext('pubDate') or '').date().isoformat()
                except (TypeError, ValueError):
                    published = ''
                expected.append({
                    'title': item.findtext('title') or '',
                    'link': item.findtext('link') or '',
                    'date': published,
                    'text': re.sub(r'\s+', ' ', item.findtext('description') or '').strip(),
                })
            data = page.evaluate("""() => {
                const entries = [...document.querySelectorAll('.feed-entry')].map(article => {
                    const time = article.querySelector('time');
                    const titleLink = article.querySelector('h3 a');
                    const desc = [...article.querySelectorAll('p')].find(p =>
                        !p.classList.contains('news-meta') && !p.querySelector('a.news-more'));
                    return {
                        date: time ? (time.getAttribute('datetime') || time.textContent.trim()) : '',
                        title: titleLink ? titleLink.textContent.trim() : '',
                        href: titleLink ? titleLink.href : '',
                        text: desc ? desc.textContent.replace(/\\s+/g, ' ').trim() : '',
                        links: [...article.querySelectorAll('a')].map(a => a.href)
                    };
                });
                const alternate = [...document.querySelectorAll('link[rel="alternate"][type="application/rss+xml"]')];
                return {
                    root: document.documentElement.tagName.toLowerCase(),
                    h1: document.querySelector('h1') ? document.querySelector('h1').textContent.trim() : '',
                    pageTitle: document.title,
                    entries,
                    alternate: alternate.map(link => link.href),
                    address: document.querySelector('.feed-address code') ? document.querySelector('.feed-address code').textContent.trim() : '',
                    rawXml: document.querySelectorAll('rss, channel, item, parsererror').length,
                    links: [...new Set([...document.querySelectorAll('a[href]')].map(a => a.href))]
                };
            }""")
            if data['root'] != 'html' or data['rawXml'] != 0:
                fail(f'{label}: raw XML tree rendered (root={data["root"]}, xml-nodes={data["rawXml"]})')
            if data['h1'] != channel_title:
                fail(f'{label}: feed title mismatch: {data["h1"]!r} != {channel_title!r}')
            if channel_title not in data['pageTitle']:
                fail(f'{label}: document title misses feed title')
            if not data['entries'] or len(data['entries']) < 3:
                fail(f'{label}: preview shows fewer than three entries: {len(data["entries"])}')
            if len(data['entries']) != len(expected):
                fail(f'{label}: preview has {len(data["entries"])} entries, XML has {len(expected)}')
            for index, (actual, wanted) in enumerate(zip(data['entries'], expected), 1):
                if actual['date'] != wanted['date'] or not actual['date']:
                    fail(f'{label}: entry {index} date {actual["date"]!r} != {wanted["date"]!r}')
                if actual['title'] != wanted['title']:
                    fail(f'{label}: entry {index} title {actual["title"]!r} != {wanted["title"]!r}')
                if actual['text'] != wanted['text']:
                    fail(f'{label}: entry {index} text does not match XML')
                if _route(actual['href']) != _route(wanted['link']):
                    fail(f'{label}: entry {index} link {actual["href"]!r} != {wanted["link"]!r}')
                if not any(_route(link) == _route(wanted['link']) for link in actual['links']):
                    fail(f'{label}: entry {index} has no link to its target page')
                stats['entries_checked'] += 1
            expected_xml = BASE + xml_route
            if data['address'] != expected_xml:
                fail(f'{label}: feed address box {data["address"]!r} != {expected_xml!r}')
            if data['alternate'] != [expected_xml]:
                fail(f'{label}: alternate link {data["alternate"]} != [{expected_xml!r}]')
            if any(urlsplit(link).path.endswith('.xml') for link in data['links']):
                fail(f'{label}: visible link points directly to a .xml address')
            section_response = context.request.get(base + section_route, timeout=15000)
            section_alts = _alternates(section_response.text()) if section_response.status == 200 else []
            if section_response.status != 200:
                fail(f'{label}: section page {section_route} HTTP {section_response.status}')
            if section_alts != [expected_xml]:
                fail(f'{label}: section page alternate {section_alts} != [{expected_xml!r}]')
            stats['alternate_checks'] += 1
            # All HTTP(S) links on the preview page must answer 200.
            for link in data['links']:
                parsed = urlsplit(link)
                if parsed.scheme not in {'http', 'https'}:
                    continue
                try:
                    target_response = context.request.get(link, timeout=15000)
                except Exception as exc:
                    fail(f'{label}: link check failed for {link}: {str(exc).splitlines()[0][:140]}')
                    continue
                stats['links_checked'] += 1
                if target_response.status != 200:
                    fail(f'{label}: link {link} answered HTTP {target_response.status}')
            # Keyboard: every link must be reachable with Tab and show a focus outline.
            total_links = int(page.evaluate("""() => {
                const links = [...document.querySelectorAll('a[href]')];
                links.forEach((link, index) => link.setAttribute('data-audit-link', String(index)));
                return links.length;
            }"""))
            seen: set[int] = set()
            for _ in range(total_links * 2 + 12):
                page.keyboard.press('Tab')
                focus = page.evaluate("""() => {
                    const el = document.activeElement;
                    if (!el) return null;
                    const cs = getComputedStyle(el);
                    return {
                        idx: el.getAttribute('data-audit-link'),
                        outlineStyle: cs.outlineStyle,
                        outlineWidth: cs.outlineWidth,
                        boxShadow: cs.boxShadow
                    };
                }""")
                if not focus or focus['idx'] is None:
                    continue
                index = int(focus['idx'])
                seen.add(index)
                width = float((focus['outlineWidth'] or '0').replace('px', '') or 0)
                visible = (focus['outlineStyle'] not in {'none', ''} and width > 0) \
                    or focus['boxShadow'] not in {'none', ''}
                if not visible:
                    fail(f'{label}: link {index} has no visible keyboard focus')
                if len(seen) == total_links:
                    break
            if len(seen) != total_links:
                fail(f'{label}: only {len(seen)} of {total_links} links reachable by keyboard')
            stats['keyboard_links_checked'] += len(seen)
            stats['preview_routes'] += 1
        except Exception as exc:
            fail(f'{label}: {str(exc).splitlines()[0][:180]}')
        finally:
            page.close()
    context.close()

    # The page must stay complete without JavaScript.
    nojs_context = browser.new_context(viewport={'width': 1366, 'height': 768},
                                       reduced_motion='reduce', java_script_enabled=False)
    for locale, route, xml_route, _section_route in FEED_PREVIEWS:
        label = f'{engine}:{route}@nojs'
        page = nojs_context.new_page()
        page.set_default_timeout(8000)
        try:
            response = page.goto(base + route, wait_until='load', timeout=30000)
            if not response or response.status != 200:
                fail(f'{label}: HTTP status {response.status if response else None}')
                continue
            channel = ET.parse(ROOT / xml_route.lstrip('/')).getroot().find('channel')
            expected_title = channel.findtext('title') or ''
            items = channel.findall('item')
            if page.locator('h1').inner_text().strip() != expected_title:
                fail(f'{label}: no-JS title missing')
            if page.locator('.feed-entry').count() != len(items) or len(items) < 3:
                fail(f'{label}: no-JS entries missing or wrong count')
            if page.locator('.feed-entry time').count() != len(items) \
                    or page.locator('.feed-entry h3 a').count() != len(items):
                fail(f'{label}: no-JS entry date/title link missing')
            if page.locator('rss, channel, item, parsererror').count() != 0:
                fail(f'{label}: raw XML DOM present without JavaScript')
            address = page.locator('.feed-address code').inner_text().strip()
            if address != BASE + xml_route:
                fail(f'{label}: no-JS feed address missing')
            stats['nojs_pages'] += 1
        except Exception as exc:
            fail(f'{label}: {str(exc).splitlines()[0][:160]}')
        finally:
            page.close()
    nojs_context.close()

    # Narrow mobile viewport: no horizontal overflow.
    mobile_context = browser.new_context(viewport={'width': 390, 'height': 844},
                                         device_scale_factor=1, reduced_motion='reduce')
    for locale, route, xml_route, _section_route in FEED_PREVIEWS:
        label = f'{engine}:{route}@390x844'
        page = mobile_context.new_page()
        page.set_default_timeout(8000)
        _attach(page, label, fail)
        try:
            response = page.goto(base + route, wait_until='load', timeout=30000)
            if not response or response.status != 200:
                fail(f'{label}: HTTP status {response.status if response else None}')
                continue
            items = ET.parse(ROOT / xml_route.lstrip('/')).getroot().find('channel').findall('item')
            if page.locator('.feed-entry').count() != len(items) or len(items) < 3:
                fail(f'{label}: mobile entries missing or wrong count')
            if page.evaluate('document.documentElement.scrollWidth > innerWidth + 1'):
                fail(f'{label}: horizontal overflow at 390x844 '
                     f'({page.evaluate("document.documentElement.scrollWidth")} > {page.evaluate("innerWidth")})')
            stats['mobile_pages'] += 1
        except Exception as exc:
            fail(f'{label}: {str(exc).splitlines()[0][:160]}')
        finally:
            page.close()
    mobile_context.close()
    return stats
