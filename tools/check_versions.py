#!/usr/bin/env python3
"""Check that displayed versions, statistics, structured data and JSON agree.

Fails with a non-zero exit code on any mismatch. Run after tools/build_site.py.
"""
from __future__ import annotations

from email.utils import parsedate_to_datetime
import html as html_lib
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import sys
from urllib.parse import urlparse
import xml.etree.ElementTree as ET

from site_assets import ROOT
from site_content import (archive_url, changelog_anchor, changelog_current_url,
                          changelog_feed_preview_url, changelog_feed_url, changelog_latest_version,
                          changelog_url, feature_list, feed_preview_url, feed_url, load_all,
                          load_changelog, load_portfolio_history, load_portfolio_version,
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


def statistic_mismatches(text: str, locale: str, stats: list[dict]) -> list[str]:
    """Return conflicting visible "<number> <label>" pairs for one language."""
    expected = {item[locale].lower(): item['value'] for item in stats}
    labels = sorted(expected, key=len, reverse=True)
    pattern = re.compile(r'(?<!\d)(\d+)\s+(' + '|'.join(re.escape(label) for label in labels) + r')\b', re.I)
    visible = re.sub(r'<(style|script)\b.*?</\1>', ' ', text, flags=re.S | re.I)
    visible = html_lib.unescape(re.sub(r'<[^>]+>', ' ', visible))
    visible = re.sub(r'\s+', ' ', visible)
    mismatches = []
    for match in pattern.finditer(visible):
        label = match.group(2).lower()
        value = int(match.group(1))
        if value != expected[label]:
            mismatches.append(f'{value} {match.group(2)} != {expected[label]} {match.group(2)}')
    return mismatches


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
    # No version above the approved Faltora release ceiling may appear in public output.
    release_file = ROOT / 'tools/faltora-freigabe.json'
    try:
        release_limit = json.loads(release_file.read_text(encoding='utf-8'))['abgenommen_bis']
        major, minor, _patch = (int(part) for part in release_limit.split('.'))
    except (OSError, ValueError, KeyError):
        release_limit = None
    if release_limit is not None:
        next_version = f'{major}.{minor + 1:02d}'
        above_limit = re.compile(r'(?<![\d.])' + re.escape(next_version) + r'\.\d+(?![\d])')
        import subprocess
        config = ROOT / '_config.yml'
        excluded = re.findall(r'^  - (.+)$', config.read_text(), re.M) if config.exists() else []
        names = subprocess.check_output(
            ['git', 'ls-files', '--cached', '--others', '--exclude-standard'], cwd=ROOT, text=True).splitlines()
        text_suffixes = {'.html', '.css', '.js', '.json', '.txt', '.xml'}
        public_files = sorted({ROOT / name for name in names if Path(name).suffix.lower() in text_suffixes
                               and not any(part.startswith('.') for part in Path(name).parts)
                               and not any(name == item or name.startswith(item + '/') for item in excluded)
                               and (ROOT / name).is_file()})
        for path in public_files:
            text = path.read_text(encoding='utf-8', errors='ignore')
            if above_limit.search(text):
                fail(f'{path.relative_to(ROOT)}: version above the approved Faltora ceiling found')
    old_wrong = [r'20\s+Branchenvorlagen', r'20\s+industry\s+templates', r'\b3\s+Layouts\b',
                 r'\b3\s+layouts\b', r'\bdrei\s+Layouts\b', r'\bthree\s+layouts\b']
    for path in html_files:
        text = path.read_text(encoding='utf-8')
        relative = path.relative_to(ROOT).as_posix()
        for locale in ('de', 'en'):
            for mismatch in statistic_mismatches(text, locale, stats):
                fail(f'{relative}: statistic mismatch ({locale}): {mismatch}')
        if re.search(r'Portfolio\s+1\.', text, re.I):
            fail(f'{relative}: visible portfolio version text found')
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
                expected_props = {item[locale]: item['value'] for item in stats}
                actual_props = {prop.get('name'): prop.get('value')
                                for prop in app.get('additionalProperty', [])
                                if isinstance(prop, dict) and prop.get('@type') == 'PropertyValue'}
                if actual_props != expected_props:
                    fail(f'{relative}: structured data additionalProperty does not match statistics.json')
            item_lists = [node for node in graph if node.get('@type') == 'ItemList']
            expected_items = [(entry[locale]['title'], 'https://agutroil.github.io' + news_url(entry['id'], locale))
                              for entry in sorted_news()]
            if len(item_lists) != 1:
                fail(f'{relative}: expected one ItemList for news, found {len(item_lists)}')
            else:
                actual_items = [(item.get('name'), item.get('url')) for item in item_lists[0].get('itemListElement', [])]
                if actual_items != expected_items:
                    fail(f'{relative}: structured news ItemList does not match news.json')
        # Homepage shows exactly the two newest news entries with links.
        newest = sorted_news()
        section = re.search(r'<section[^>]+id="neuigkeiten".*?</section>', text, re.S)
        if not section:
            fail(f'{relative}: news section #neuigkeiten missing')
        else:
            block = section.group(0)
            cards = re.findall(r'<article class="news-card">', block)
            if len(cards) != 2:
                fail(f'{relative}: expected 2 news cards, found {len(cards)}')
            for entry in newest[:2]:
                link = news_url(entry['id'], locale)
                if f'href="{link}"' not in block:
                    fail(f'{relative}: missing link to newest news {link}')
                if entry[locale]['summary'] not in block:
                    fail(f'{relative}: missing summary for news {entry["id"]}')
            if f'href="{archive_url(locale)}"' not in block:
                fail(f'{relative}: missing archive link {archive_url(locale)}')
            if f'href="{changelog_current_url(locale)}"' not in block:
                fail(f'{relative}: missing changelog link {changelog_current_url(locale)}')
            if len(newest) > 2 and news_url(newest[-1]['id'], locale) in block:
                fail(f'{relative}: oldest news entry must not appear in the homepage section')

    # Faltora project pages: capabilities, visible version and structured counts.
    for locale, url in (('de', '/projekte/faltora/'), ('en', '/en/projects/faltora/')):
        path = ROOT / url.strip('/') / 'index.html'
        if not path.is_file():
            fail(f'missing project page: {path.relative_to(ROOT)}')
            continue
        relative = path.relative_to(ROOT).as_posix()
        text = path.read_text(encoding='utf-8')
        if f'Version {starting}' not in text:
            fail(f'{relative}: visible version {starting} missing')
        capabilities = re.search(r'<ul class="project-capabilities">(.*?)</ul>', text, re.S)
        block = capabilities.group(1) if capabilities else ''
        for item in stats:
            marker = f'{item["value"]} {item[locale]}'
            if marker not in block:
                fail(f'{relative}: capability statistic missing: {marker}')
        parser = Page(text)
        if not parser.jsonld:
            fail(f'{relative}: no JSON-LD found')
        else:
            graph = json.loads(parser.jsonld[0]).get('@graph', [])
            app = next((node for node in graph if node.get('@type') == 'SoftwareApplication'
                        and node.get('name') == 'Faltora'), None)
            if not app:
                fail(f'{relative}: Faltora SoftwareApplication missing')
            else:
                if app.get('softwareVersion') != starting:
                    fail(f'{relative}: structured data softwareVersion != {starting}')
                expected_props = {item[locale]: item['value'] for item in stats}
                actual_props = {prop.get('name'): prop.get('value')
                                for prop in app.get('additionalProperty', [])
                                if isinstance(prop, dict) and prop.get('@type') == 'PropertyValue'}
                if actual_props != expected_props:
                    fail(f'{relative}: structured data additionalProperty does not match statistics.json')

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

    # Portfolio version stays internal; structured data must still match the central file.
    pv = portfolio_version()
    archive = load_portfolio_history()
    archived_versions = [entry['version'] for entry in archive['entries']]
    if archived_versions != ['1.00.0', '1.01.0', '1.02.0', '1.03.0', '1.04.0']:
        fail(f'tools/content/portfolio-history.json: expected archived versions 1.00.0 to 1.04.0, found {archived_versions}')
    versioned_pages = {'index.html', 'en/index.html', '404.html', 'impressum.html',
                       'datenschutz.html', 'legal-notice.html', 'privacy.html', 'Nythara/index.html'}
    versioned_paths = {path.relative_to(ROOT).as_posix() for path in html_files}
    for path in html_files:
        relative = path.relative_to(ROOT).as_posix()
        text = path.read_text(encoding='utf-8')
        is_news = relative.startswith('neuigkeiten/') or relative.startswith('en/news/')
        markup = re.sub(r'<(style|script)\b.*?</\1>', '', text, flags=re.S | re.I)
        if 'class="site-footer"' in text or relative in versioned_pages or is_news:
            if 'site-footer-version' in markup or re.search(r'Portfolio\s+1\.', markup, re.I):
                fail(f'{relative}: footer must not show a portfolio version')
        page = Page(text)
        for block in page.jsonld:
            try:
                graph = json.loads(block).get('@graph', [])
            except ValueError:
                continue
            for node in graph:
                if node.get('@type') == 'WebSite' and 'version' in node and node['version'] != pv:
                    fail(f'{relative}: WebSite structured data version {node["version"]!r} != {pv}')
        if 'class="site-footer"' in text:
            page_locale = 'en' if '<html lang="en"' in text[:400] else 'de'
            expected_changelog = f'href="{changelog_current_url(page_locale)}"'
            if expected_changelog not in text:
                fail(f'{relative}: footer misses changelog link {expected_changelog}')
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
                           f'href="{feed_preview_url(locale)}"', f'href="{timeline_url(locale)}"',
                           f'href="{changelog_current_url(locale)}"',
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
        if f'href="{changelog_current_url(locale)}"' not in text:
            fail(f'{relative}: timeline misses changelog link {changelog_current_url(locale)}')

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

    # Changelog archive: content, pages, feeds, portfolio section and structured data.
    changelog = load_changelog()['entries']
    portfolio_history = load_portfolio_version()['history']
    latest = changelog_latest_version()
    if len(changelog) != 53:
        fail(f'changelog.json: expected 53 entries, found {len(changelog)}')
    versions_seen = [entry['version'] for entry in changelog]
    if len(versions_seen) != len(set(versions_seen)):
        duplicates = sorted({version for version in versions_seen if versions_seen.count(version) > 1})
        fail(f'changelog.json: duplicate versions: {", ".join(duplicates)}')
    for required_version in ('1.35.0', '1.34.0'):
        if versions_seen.count(required_version) != 1:
            fail(f'changelog.json: expected version {required_version} exactly once')
    if versions_seen[:2] != ['1.35.0', '1.34.0']:
        fail('changelog.json: expected 1.35.0 first and 1.34.0 second')
    for entry in changelog:
        if len(entry['changes']['de']) != len(entry['changes']['en']):
            fail(f'changelog.json: entry {entry["version"]} has different DE/EN change counts')
    if latest != starting:
        fail(f'changelog.json: latest entry {latest} != Faltora {starting}')
    if any(entry['version'] == '0.7.0' for entry in changelog):
        fail('changelog.json: undocumented 0.7.0 must not be listed')
    forbidden_in_content = [
        re.compile(r'\b(?:core|admin|site|docs|tests|themes|scripts|tools|storage|lang|components)/'),
        re.compile(r'\.(?:php|json|md|css|js)\b'),
        re.compile(r'\b(?:P-AW|F-|E-)\d+\b'),
    ]
    for entry in changelog:
        for locale in ('de', 'en'):
            visible = ' '.join([entry['summary'][locale], *entry['changes'][locale]])
            for pattern in forbidden_in_content:
                if pattern.search(visible):
                    fail(f'changelog.json: entry {entry["version"]} {locale} contains forbidden detail: {pattern.pattern}')
    for item in portfolio_history:
        for locale in ('de', 'en'):
            for pattern in forbidden_in_content:
                if pattern.search(item['benefit'][locale]):
                    fail(f'portfolio-version.json: {item["version"]} benefit.{locale} contains forbidden detail: {pattern.pattern}')
    type_labels = {'feature': {'de': 'Erweiterung', 'en': 'Enhancement'},
                   'fix': {'de': 'Fehlerbehebung', 'en': 'Bug fix'}}
    majors = []
    for entry in changelog:
        major = entry['version'].split('.')[0]
        if major not in majors:
            majors.append(major)
    for locale in ('de', 'en'):
        page_path = ROOT / changelog_url(locale).lstrip('/') / 'index.html'
        if not page_path.is_file():
            fail(f'missing changelog page: {page_path.relative_to(ROOT)}')
        else:
            relative = page_path.relative_to(ROOT).as_posix()
            text = page_path.read_text(encoding='utf-8')
            page = Page(text)
            for marker in ('id="changelog-filters"', 'id="changelog-search"', 'id="changelog-type"',
                           'id="changelog-year"', 'id="changelog-reset"', 'id="changelog-count"',
                           'id="changelog-empty"', 'id="changelog-list"',
                           f'href="{changelog_feed_preview_url(locale)}"',
                           f'href="{BASE + changelog_feed_url(locale)}"',
                           f'href="{changelog_url(locale)}"',
                           'rel="alternate" type="application/rss+xml"'):
                if marker not in text:
                    fail(f'{relative}: changelog marker missing: {marker}')
            if f'href="#{changelog_anchor(latest)}"' not in text and changelog_anchor(latest) not in page.ids:
                fail(f'{relative}: latest anchor {changelog_anchor(latest)} missing')
            for major in majors:
                if f'major-{major}' not in page.ids or f'href="#major-{major}"' not in text:
                    fail(f'{relative}: major jump link or anchor missing: major-{major}')
            for required_major in ('1', '0'):
                if f'major-{required_major}' not in page.ids or f'href="#major-{required_major}"' not in text:
                    fail(f'{relative}: required jump link or anchor missing: major-{required_major}')
            markup = re.sub(r'<(style|script)\b.*?</\1>', '', text, flags=re.S | re.I)
            for forbidden in ('portfolio-versionen', 'portfolio-version', 'Portfolio 1.',
                              'Portfolio-Versionen', 'Portfolio versions', 'portfolio-1-'):
                if forbidden in markup:
                    fail(f'{relative}: portfolio version display must be removed: {forbidden}')
            if text.count('class="changelog-entry"') != len(changelog):
                fail(f'{relative}: expected {len(changelog)} changelog entries, found {text.count("class=\"changelog-entry\"")}')
            for index, entry in enumerate(changelog):
                anchor = changelog_anchor(entry['version'])
                open_attr = ' open=""' if index == 0 else ''
                if f'<details class="changelog-details" id="{anchor}"{open_attr}>' not in text:
                    fail(f'{relative}: details tag, anchor or open state wrong for {entry["version"]}')
                if f'data-type="{entry["type"]}" data-year="{entry["date"][:4]}"' not in text:
                    fail(f'{relative}: filter attributes missing for {entry["version"]}')
                if f'Faltora {entry["version"]}' not in text or entry['summary'][locale] not in text:
                    fail(f'{relative}: version or summary missing for {entry["version"]}')
                if type_labels[entry['type']][locale] not in text:
                    fail(f'{relative}: type label missing for {entry["version"]}')
                for change in entry['changes'][locale]:
                    escaped_change = change.replace('&', '&amp;').replace('"', '&quot;').replace("'", '&#x27;')
                    if change not in text and escaped_change not in text:
                        fail(f'{relative}: change missing for {entry["version"]}: {change[:40]}')
                for news_id in entry.get('news', []):
                    if news_url(news_id, locale) not in page.links:
                        fail(f'{relative}: news link missing for {entry["version"]}: {news_id}')
            if not page.jsonld:
                fail(f'{relative}: changelog JSON-LD missing')
            else:
                graph = json.loads(page.jsonld[0]).get('@graph', [])
                collections = [node for node in graph if node.get('@type') == 'CollectionPage']
                if len(collections) != 1:
                    fail(f'{relative}: expected one CollectionPage, found {len(collections)}')
                else:
                    collection = collections[0]
                    if collection.get('inLanguage') != locale:
                        fail(f'{relative}: CollectionPage inLanguage mismatch')
                    is_part = collection.get('isPartOf', {})
                    if is_part.get('@type') != 'WebSite' or is_part.get('version') != pv:
                        fail(f'{relative}: WebSite version in changelog structured data != {pv}')
                    about = collection.get('about', {})
                    if about.get('name') != 'Faltora' or about.get('softwareVersion') != latest:
                        fail(f'{relative}: Faltora softwareVersion in changelog structured data != {latest}')
                    item_list = collection.get('mainEntity', {})
                    expected_items = [(f'Faltora {entry["version"]}',
                                       BASE + changelog_url(locale) + '#' + changelog_anchor(entry['version']))
                                      for entry in changelog]
                    actual_items = [(item.get('name'), item.get('url'))
                                    for item in item_list.get('itemListElement', [])]
                    if item_list.get('@type') != 'ItemList' or item_list.get('numberOfItems') != len(changelog):
                        fail(f'{relative}: changelog ItemList metadata mismatch')
                    if actual_items != expected_items:
                        fail(f'{relative}: changelog ItemList does not match changelog.json')
                if not any(node.get('@type') == 'BreadcrumbList' for node in graph):
                    fail(f'{relative}: changelog BreadcrumbList missing')

        feed_path = ROOT / changelog_feed_url(locale).lstrip('/')
        if not feed_path.is_file():
            fail(f'missing changelog feed: {feed_path.relative_to(ROOT)}')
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
        if (channel.findtext('link') or '') != BASE + changelog_url(locale):
            fail(f'{relative}: channel link does not match changelog URL')
        self_link = channel.find(f'{ATOM}link')
        if self_link is None or self_link.get('rel') != 'self' or self_link.get('href') != BASE + changelog_feed_url(locale):
            fail(f'{relative}: atom:link self does not match feed URL')
        if not channel.findtext('description') or not channel.findtext('title'):
            fail(f'{relative}: channel title or description missing')
        try:
            parsedate_to_datetime(channel.findtext('lastBuildDate') or '')
        except (TypeError, ValueError):
            fail(f'{relative}: invalid lastBuildDate')
        items = channel.findall('item')
        expected_count = len(changelog)
        if len(items) != expected_count:
            fail(f'{relative}: expected {expected_count} feed items, found {len(items)}')
        feed_text = feed_path.read_text(encoding='utf-8')
        if 'Portfolio 1.' in feed_text or '#portfolio-' in feed_text:
            fail(f'{relative}: portfolio version feed entry found')
        for item, entry in zip(items, changelog):
            link = BASE + changelog_url(locale) + '#' + changelog_anchor(entry['version'])
            expected_title = f'Faltora {entry["version"]} – {entry["summary"][locale]}'
            expected_description = entry['summary'][locale] + ' ' + ' '.join(entry['changes'][locale])
            categories = [node.text for node in item.findall('category')]
            if (item.findtext('title') or '') != expected_title or (item.findtext('link') or '') != link:
                fail(f'{relative}: feed item title/link mismatch for {entry["version"]}')
            if (item.findtext('guid') or '') != link or (item.findtext('description') or '') != expected_description:
                fail(f'{relative}: feed item guid/description mismatch for {entry["version"]}')
            if categories != ['Faltora', type_labels[entry['type']][locale]]:
                fail(f'{relative}: feed item categories mismatch for {entry["version"]}')
            guid = item.find('guid')
            if guid is None or guid.get('isPermaLink') != 'true':
                fail(f'{relative}: feed item {entry["version"]} guid is not a permalink')
            try:
                parsed = parsedate_to_datetime(item.findtext('pubDate') or '')
                if parsed.date().isoformat() != entry['date']:
                    fail(f'{relative}: feed item {entry["version"]} pubDate does not match date')
            except (TypeError, ValueError):
                fail(f'{relative}: feed item {entry["version"]} has invalid pubDate')
    from check_version_literals import run_checks as literal_checks
    errors.extend(literal_checks())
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
