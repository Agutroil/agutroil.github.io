#!/usr/bin/env python3
"""Check that displayed versions, statistics, structured data and JSON agree.

Fails with a non-zero exit code on any mismatch. Run after tools/build_site.py.
"""
from __future__ import annotations

from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import sys
from urllib.parse import urlparse
import xml.etree.ElementTree as ET

from site_assets import ROOT
from site_content import (archive_url, feature_list, feed_url, load_all,
                          load_statistics, news_url, portfolio_version,
                          sorted_news, timeline_url)

BASE = 'https://agutroil.github.io'
ATOM = '{http://www.w3.org/2005/Atom}'


class Page(HTMLParser):
    def __init__(self, text: str):
        super().__init__(convert_charrefs=True)
        self.ids = set()
        self.links = []
        self.jsonld = []
        self.scripts = []
        self._script = None
        self._in_jsonld = False
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        info = dict(attrs)
        if 'id' in info:
            self.ids.add(info['id'])
        if tag == 'a' and info.get('href'):
            self.links.append(info['href'])
        if tag == 'script':
            self._script = {'type': info.get('type'), 'text': ''}
            self._in_jsonld = info.get('type') == 'application/ld+json'

    def handle_data(self, data):
        if self._script is not None:
            self._script['text'] += data

    def handle_endtag(self, tag):
        if tag == 'script' and self._script is not None:
            if self._in_jsonld:
                self.jsonld.append(self._script['text'])
            self._script = None
            self._in_jsonld = False


def _html_files() -> list[Path]:
    import subprocess
    names = subprocess.check_output(
        ['git', 'ls-files', '--cached', '--others', '--exclude-standard'], cwd=ROOT, text=True).splitlines()
    return sorted(p for p in (ROOT / name for name in names)
                  if p.suffix == '.html' and p.is_file()
                  and not any(part in {'tools', 'docs'} for part in p.relative_to(ROOT).parts)
                  and p.name != 'google13e11fd3f22aedac.html')


def run_checks() -> list[str]:
    errors: list[str] = []
    content = load_all()
    versions = content['versions']
    stats = load_statistics()['statistics']
    starting = versions['startingPoint']
    known_versions = {entry['version'] for entry in versions['entries']}

    def fail(message: str):
        errors.append(message)

    html_files = _html_files()
    old_wrong = [r'20\s+Branchenvorlagen', r'20\s+industry\s+templates', r'\b3\s+Layouts\b',
                 r'\b3\s+layouts\b', r'\bdrei\s+Layouts\b', r'\bthree\s+layouts\b']
    for path in html_files:
        text = path.read_text(encoding='utf-8')
        relative = path.relative_to(ROOT).as_posix()
        for pattern in old_wrong:
            if re.search(pattern, text, re.I):
                fail(f'{relative}: obsolete statistic found: {pattern}')
        if re.search(r'Branchenvorlagen', text, re.I):
            fail(f'{relative}: obsolete term "Branchenvorlagen" found')
        if path.name == 'index.html' and len(path.relative_to(ROOT).parts) <= 2:
            continue
        for value in re.findall(r'<meta[^>]+(?:name|property)="(?:description|og:title|og:description|twitter:title|twitter:description)"[^>]+content="([^"]*)"', text, re.I):
            if re.search(r'20\s+Branchenvorlagen|\b3\s+Layouts\b|20\s+industry\s+templates|\b3\s+layouts\b|drei\s+Layouts|three\s+layouts', value, re.I):
                fail(f'{relative}: obsolete statistic in metadata: {value}')

    for locale, path in (('de', ROOT / 'index.html'), ('en', ROOT / 'en/index.html')):
        if not path.is_file():
            fail(f'missing homepage: {path.relative_to(ROOT)}')
            continue
        relative = path.relative_to(ROOT).as_posix()
        text = path.read_text(encoding='utf-8')
        for item in stats:
            marker = f'<b>{item["value"]}</b> {item[locale]}'
            if marker not in text:
                fail(f'{relative}: statistic display missing: {marker}')
        for item in feature_list(locale):
            if item not in text:
                fail(f'{relative}: feature list value missing: {item}')
        if f'Faltora Studio {starting}' not in text:
            fail(f'{relative}: current version Faltora Studio {starting} not shown')
        parser = Page(text)
        if not parser.jsonld:
            fail(f'{relative}: no JSON-LD found')
        else:
            graph = json.loads(parser.jsonld[0]).get('@graph', [])
            mentions = []
            for node in graph:
                if isinstance(node.get('mentions'), dict):
                    mentions.append(node['mentions'])
                elif node.get('@type') == 'SoftwareApplication':
                    mentions.append(node)
            if not mentions:
                fail(f'{relative}: SoftwareApplication structured data missing')
            for app in mentions:
                if app.get('name') != 'Faltora':
                    continue
                if app.get('softwareVersion') != starting:
                    fail(f'{relative}: structured data softwareVersion {app.get("softwareVersion")!r} != {starting}')
                features = app.get('featureList')
                if not isinstance(features, list) or sorted(features) != sorted(feature_list(locale)):
                    fail(f'{relative}: structured data featureList does not match statistics.json')
            item_lists = [node for node in graph if node.get('@type') == 'ItemList']
            expected_items = [(entry[locale]['title'], 'https://agutroil.github.io' + news_url(entry['id'], locale))
                              for entry in sorted_news()]
            if len(item_lists) != 1:
                fail(f'{relative}: expected one ItemList for news, found {len(item_lists)}')
            else:
                actual_items = [(item.get('name'), item.get('url')) for item in item_lists[0].get('itemListElement', [])]
                if actual_items != expected_items:
                    fail(f'{relative}: structured news ItemList does not match news.json')
        # Homepage shows exactly the three newest news entries with links.
        newest = sorted_news()
        section = re.search(r'<section[^>]+id="neuigkeiten".*?</section>', text, re.S)
        if not section:
            fail(f'{relative}: news section #neuigkeiten missing')
        else:
            block = section.group(0)
            cards = re.findall(r'<article class="news-card">', block)
            if len(cards) != 3:
                fail(f'{relative}: expected 3 news cards, found {len(cards)}')
            for entry in newest[:3]:
                link = news_url(entry['id'], locale)
                if f'href="{link}"' not in block:
                    fail(f'{relative}: missing link to newest news {link}')
                if entry[locale]['summary'] not in block:
                    fail(f'{relative}: missing summary for news {entry["id"]}')
            if f'href="{archive_url(locale)}"' not in block:
                fail(f'{relative}: missing archive link {archive_url(locale)}')
            if len(newest) > 3 and news_url(newest[-1]['id'], locale) in block:
                fail(f'{relative}: oldest news entry must not appear in the homepage section')

    # Structured/news consistency: versions and package IDs are never invented.
    for entry in sorted_news():
        if entry.get('version') and entry['version'] not in known_versions:
            fail(f'news.json: entry {entry["id"]} uses version {entry["version"]} not in versions.json')
        for locale in ('de', 'en'):
            path = ROOT / news_url(entry['id'], locale).lstrip('/') / 'index.html'
            if not path.is_file():
                fail(f'missing news page: {path.relative_to(ROOT)}')
                continue
            relative = path.relative_to(ROOT).as_posix()
            text = path.read_text(encoding='utf-8')
            page = Page(text)
            if not page.jsonld:
                fail(f'{relative}: missing JSON-LD')
                continue
            nodes = json.loads(page.jsonld[0]).get('@graph', [])
            articles = [n for n in nodes if n.get('@type') == 'NewsArticle']
            if len(articles) != 1:
                fail(f'{relative}: expected one NewsArticle, found {len(articles)}')
                continue
            article = articles[0]
            if article.get('headline') != entry[locale]['title']:
                fail(f'{relative}: headline does not match news.json')
            if article.get('datePublished') != entry['date']:
                fail(f'{relative}: datePublished does not match news.json')
            if article.get('inLanguage') != locale:
                fail(f'{relative}: inLanguage does not match page language')
            about = article.get('about', {})
            if about.get('name') != entry['project']:
                fail(f'{relative}: about.name does not match news.json project')
            if entry.get('version'):
                if about.get('softwareVersion') != entry['version']:
                    fail(f'{relative}: softwareVersion does not match news.json version')
                if entry['version'] not in text:
                    fail(f'{relative}: version {entry["version"]} not displayed')
            elif about.get('softwareVersion'):
                fail(f'{relative}: unexpected softwareVersion for entry without version')
            if entry[locale]['title'] not in text:
                fail(f'{relative}: title not displayed')
            if entry['date'] not in text:
                fail(f'{relative}: date not displayed')
            for paragraph in entry[locale]['body']:
                if paragraph.replace('&', '&amp;').replace('"', '&quot;') not in text and paragraph not in text:
                    fail(f'{relative}: body paragraph missing')
            if entry.get('image'):
                src = entry['image'][locale]
                if f'src="{src}"' not in text:
                    fail(f'{relative}: news image missing: {src}')
            archive = archive_url(locale)
            if archive not in page.links:
                fail(f'{relative}: back link to archive missing')
            counterpart = news_url(entry['id'], 'en' if locale == 'de' else 'de')
            if f'hreflang="{ "en" if locale == "de" else "de" }" href="https://agutroil.github.io{counterpart}"' not in text:
                fail(f'{relative}: language switch link missing')
    for locale in ('de', 'en'):
        path = ROOT / archive_url(locale).lstrip('/') / 'index.html'
        if not path.is_file():
            fail(f'missing news archive: {path.relative_to(ROOT)}')
            continue
        page = Page(path.read_text(encoding='utf-8'))
        for entry in sorted_news():
            link = news_url(entry['id'], locale)
            if link not in page.links:
                fail(f'{path.relative_to(ROOT)}: archive misses link {link}')
        if not page.jsonld:
            fail(f'{path.relative_to(ROOT)}: archive JSON-LD missing')

    # Portfolio version display and structured data must match the central file.
    pv = portfolio_version()
    versioned_pages = {'index.html', 'en/index.html', '404.html', 'impressum.html',
                       'datenschutz.html', 'legal-notice.html', 'privacy.html', 'Nythara/index.html'}
    versioned_paths = {path.relative_to(ROOT).as_posix() for path in html_files}
    for path in html_files:
        relative = path.relative_to(ROOT).as_posix()
        text = path.read_text(encoding='utf-8')
        is_news = relative.startswith('neuigkeiten/') or relative.startswith('en/news/')
        if 'class="site-footer"' in text or relative in versioned_pages or is_news:
            if f'Portfolio {pv}' not in text or 'site-footer-version' not in text:
                fail(f'{relative}: footer does not show Portfolio {pv}')
        page = Page(text)
        for block in page.jsonld:
            try:
                graph = json.loads(block).get('@graph', [])
            except ValueError:
                continue
            for node in graph:
                if node.get('@type') == 'WebSite' and 'version' in node and node['version'] != pv:
                    fail(f'{relative}: WebSite structured data version {node["version"]!r} != {pv}')
        if relative in {'index.html', 'en/index.html', '404.html'} and relative != '404.html':
            graph = json.loads(page.jsonld[0])['@graph'] if page.jsonld else []
            websites = [node for node in graph if node.get('@type') == 'WebSite']
            if not websites or any(node.get('version') != pv for node in websites):
                fail(f'{relative}: WebSite structured data must carry Portfolio {pv}')
        if relative in versioned_pages and relative not in versioned_paths:
            fail(f'{relative}: required page missing')

    # News archive filters, timeline and RSS feeds.
    for locale in ('de', 'en'):
        archive_path = ROOT / archive_url(locale).lstrip('/') / 'index.html'
        if not archive_path.is_file():
            fail(f'missing news archive: {archive_path.relative_to(ROOT)}')
        else:
            relative = archive_path.relative_to(ROOT).as_posix()
            text = archive_path.read_text(encoding='utf-8')
            page = Page(text)
            for marker in ('id="news-filters"', 'id="news-search"', 'id="news-category"',
                           'id="news-project"', 'id="news-year"', 'id="news-reset"',
                           'id="news-empty"', 'id="news-list"', 'id="news-count"',
                           f'href="{feed_url(locale)}"', f'href="{timeline_url(locale)}"',
                           f'rel="alternate" type="application/rss+xml"',
                           f'href="{BASE + feed_url(locale)}"'):
                if marker not in text:
                    fail(f'{relative}: archive filter or navigation marker missing: {marker}')
            for entry in sorted_news():
                marker = (f'data-category="{entry["category"]}" data-project="{entry["project"]}" '
                          f'data-year="{entry["date"][:4]}"')
                if marker not in text:
                    fail(f'{relative}: filter attributes missing for {entry["id"]}')
            if not page.jsonld:
                fail(f'{relative}: archive JSON-LD missing')

        timeline_path = ROOT / timeline_url(locale).lstrip('/') / 'index.html'
        if not timeline_path.is_file():
            fail(f'missing timeline page: {timeline_path.relative_to(ROOT)}')
            continue
        relative = timeline_path.relative_to(ROOT).as_posix()
        text = timeline_path.read_text(encoding='utf-8')
        page = Page(text)
        year_prefix = 'jahr' if locale == 'de' else 'year'
        years = sorted({entry['date'][:4] for entry in sorted_news()}, reverse=True)
        for year in years:
            anchor = f'{year_prefix}-{year}'
            if f'id="{anchor}"' not in text or f'href="#{anchor}"' not in text:
                fail(f'{relative}: year jump link or anchor missing: {anchor}')
        for entry in sorted_news():
            link = news_url(entry['id'], locale)
            if link not in page.links or entry[locale]['title'] not in text:
                fail(f'{relative}: timeline misses entry {entry["id"]}')
            if entry[locale]['summary'] not in text:
                fail(f'{relative}: timeline misses summary for {entry["id"]}')
        if not page.jsonld:
            fail(f'{relative}: timeline JSON-LD missing')
        if f'rel="alternate" type="application/rss+xml"' not in text:
            fail(f'{relative}: RSS alternate link missing')

        feed_path = ROOT / feed_url(locale).lstrip('/')
        if not feed_path.is_file():
            fail(f'missing RSS feed: {feed_path.relative_to(ROOT)}')
            continue
        relative = feed_path.relative_to(ROOT).as_posix()
        try:
            rss = ET.parse(feed_path).getroot()
        except ET.ParseError as error:
            fail(f'{relative}: invalid XML: {error}')
            continue
        if rss.tag != 'rss' or rss.get('version') != '2.0':
            fail(f'{relative}: expected RSS 2.0 root')
        channel = rss.find('channel')
        if channel is None:
            fail(f'{relative}: missing channel')
            continue
        if (channel.findtext('link') or '') != BASE + archive_url(locale):
            fail(f'{relative}: channel link does not match archive URL')
        self_link = channel.find(f'{ATOM}link')
        if self_link is None or self_link.get('rel') != 'self' or self_link.get('href') != BASE + feed_url(locale):
            fail(f'{relative}: atom:link self does not match feed URL')
        if not channel.findtext('description') or not channel.findtext('title'):
            fail(f'{relative}: channel title or description missing')
        if not channel.findtext('lastBuildDate'):
            fail(f'{relative}: channel lastBuildDate missing')
        else:
            try:
                parsedate_to_datetime(channel.findtext('lastBuildDate'))
            except (TypeError, ValueError):
                fail(f'{relative}: invalid lastBuildDate')
        items = channel.findall('item')
        if len(items) != len(sorted_news()):
            fail(f'{relative}: expected {len(sorted_news())} feed items, found {len(items)}')
        for item, entry in zip(items, sorted_news()):
            localized = entry[locale]
            link = BASE + news_url(entry['id'], locale)
            expected = {
                'title': localized['title'], 'link': link, 'guid': link,
                'description': localized['summary'], 'category': entry['category'],
            }
            for field, value in expected.items():
                if (item.findtext(field) or '') != value:
                    fail(f'{relative}: item {entry["id"]} field {field} does not match content')
            guid = item.find('guid')
            if guid is None or guid.get('isPermaLink') != 'true':
                fail(f'{relative}: item {entry["id"]} guid is not a permalink')
            if urlparse(link).scheme != 'https' or not link.startswith(BASE + '/'):
                fail(f'{relative}: item {entry["id"]} link is not absolute')
            try:
                parsed = parsedate_to_datetime(item.findtext('pubDate') or '')
                if parsed.date().isoformat() != entry['date']:
                    fail(f'{relative}: item {entry["id"]} pubDate does not match date')
            except (TypeError, ValueError):
                fail(f'{relative}: item {entry["id"]} has invalid pubDate')

    # Changelog versions must exist in the version history.
    for entry in content['changelog']['entries']:
        if entry['version'] not in known_versions:
            fail(f'changelog.json: version {entry["version"]} not in versions.json')
    return errors


def main() -> int:
    errors = run_checks()
    if errors:
        for error in errors:
            print('FAIL:', error)
        return 1
    print('PASS: versions, statistics, structured data and news match the central JSON.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
