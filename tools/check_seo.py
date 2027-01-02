#!/usr/bin/env python3
"""Check search-engine metadata, language alternates, JSON-LD and sitemap locally.

No network requests. Exit code 0 means all 30 pages, metadata pairs, structured
data requirements and sitemap references match the project rules.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET

from site_assets import ROOT, image_size
from site_content import load_projects, load_seo, load_statistics, load_versions
from check_website import Document

BASE = 'https://agutroil.github.io'
FORBIDDEN_KEYS = {'aggregateRating', 'review', 'reviews', 'offers', 'price',
                  'priceRange', 'availability', 'ratingValue', 'reviewCount'}

PAIRS = {
    '/': '/en/', '/en/': '/',
    '/neuigkeiten/': '/en/news/', '/en/news/': '/neuigkeiten/',
    '/neuigkeiten/verlauf/': '/en/news/timeline/', '/en/news/timeline/': '/neuigkeiten/verlauf/',
    '/neuigkeiten/faltora-1-28-1-darstellung/': '/en/news/faltora-1-28-1-darstellung/',
    '/en/news/faltora-1-28-1-darstellung/': '/neuigkeiten/faltora-1-28-1-darstellung/',
    '/neuigkeiten/faltora-zentrale-versionsverwaltung/': '/en/news/faltora-zentrale-versionsverwaltung/',
    '/en/news/faltora-zentrale-versionsverwaltung/': '/neuigkeiten/faltora-zentrale-versionsverwaltung/',
    '/neuigkeiten/portfolio-designbibliothek/': '/en/news/portfolio-designbibliothek/',
    '/en/news/portfolio-designbibliothek/': '/neuigkeiten/portfolio-designbibliothek/',
    '/neuigkeiten/update-architekturkonzept/': '/en/news/update-architekturkonzept/',
    '/en/news/update-architekturkonzept/': '/neuigkeiten/update-architekturkonzept/',
    '/changelog/': '/en/changelog/', '/en/changelog/': '/changelog/',
    '/projekte/': '/en/projects/', '/en/projects/': '/projekte/',
    '/projekte/faltora/': '/en/projects/faltora/', '/en/projects/faltora/': '/projekte/faltora/',
    '/projekte/agutroil/': '/en/projects/agutroil/', '/en/projects/agutroil/': '/projekte/agutroil/',
    '/impressum.html': '/legal-notice.html', '/legal-notice.html': '/impressum.html',
    '/datenschutz.html': '/privacy.html', '/privacy.html': '/datenschutz.html',
    '/suche/': '/en/search/', '/en/search/': '/suche/',
}
EXEMPT_LANGUAGES = {'/404.html', '/Nythara/'}


def file_for(url: str) -> Path:
    return ROOT / (url.lstrip('/') + 'index.html' if url.endswith('/') else url.lstrip('/'))


def is_english(url: str) -> bool:
    return url.startswith('/en/') or url in ('/legal-notice.html', '/privacy.html')


def link_alternates(text: str) -> dict[str, list[str]]:
    alternates: dict[str, list[str]] = {}
    for tag in re.findall(r'<link\b[^>]*>', text, re.I):
        attrs = dict(re.findall(r'([a-zA-Z:-]+)\s*=\s*"([^"]*)"', tag))
        if attrs.get('rel') == 'alternate' and 'hreflang' in attrs:
            alternates.setdefault(attrs['hreflang'], []).append(attrs.get('href', ''))
    return alternates


def walk_nodes(value):
    if isinstance(value, dict):
        if '@type' in value:
            yield value
        for child in value.values():
            yield from walk_nodes(child)
    elif isinstance(value, list):
        for child in value:
            yield from walk_nodes(child)


def count_properties(node: dict, locale: str) -> dict[str, int]:
    expected = {item[locale]: item['value'] for item in load_statistics()['statistics']}
    actual = {}
    for prop in node.get('additionalProperty', []):
        if isinstance(prop, dict) and prop.get('@type') == 'PropertyValue':
            actual[prop.get('name')] = prop.get('value')
    return {'ok': actual == expected, 'actual': actual, 'expected': expected}


def audit() -> tuple[dict, list[str]]:
    errors: list[str] = []
    meta = load_seo()['pages']
    expected_pages = set(meta)
    if len(expected_pages) != 30:
        errors.append(f'seo.json: expected 30 pages, found {len(expected_pages)}')
    versions = load_versions()['startingPoint']
    actual_titles: dict[str, str] = {}
    actual_descriptions: dict[str, str] = {}
    documents: dict[str, Document] = {}
    texts: dict[str, str] = {}
    indexable: set[str] = set()
    sitemap_urls: set[str] = set()

    for url in sorted(expected_pages):
        path = file_for(url)
        if not path.is_file():
            errors.append(f'{url}: file missing ({path.relative_to(ROOT)})')
            continue
        text = path.read_text(encoding='utf-8')
        texts[url] = text
        doc = Document(text)
        documents[url] = doc
        canonical = BASE + url
        if doc.titles != [meta[url]['title']]:
            errors.append(f'{url}: title does not match seo.json or is not unique')
        if doc.meta.get('description') != [meta[url]['description']]:
            errors.append(f'{url}: description does not match seo.json')
        if doc.headings.count(1) != 1:
            errors.append(f'{url}: expected one H1, found {doc.headings.count(1)}')
        if url == '/Nythara/':
            if doc.canonicals:
                errors.append(f'{url}: archived redirect must not have a canonical, found {doc.canonicals}')
        elif doc.canonicals != [canonical]:
            errors.append(f'{url}: canonical must be {canonical}, found {doc.canonicals}')
        robots = ' '.join(doc.meta.get('robots', []))
        if not robots:
            errors.append(f'{url}: robots meta missing')
        if 'noindex' not in robots:
            indexable.add(canonical)
        actual_titles[url] = meta[url]['title']
        actual_descriptions[url] = meta[url]['description']

        # Language alternates and reciprocity.
        alternates = link_alternates(text)
        if url in EXEMPT_LANGUAGES:
            if alternates:
                errors.append(f'{url}: no language alternates expected on noindex redirect/error page')
            if 'noindex' not in robots:
                errors.append(f'{url}: expected noindex')
        elif url not in PAIRS:
            errors.append(f'{url}: no language pair defined')
        else:
            other = PAIRS[url]
            if is_english(url):
                de_url, en_url = other, url
            else:
                de_url, en_url = url, other
            expected = {'de': [BASE + de_url], 'en': [BASE + en_url], 'x-default': [BASE + de_url]}
            if alternates != expected:
                errors.append(f'{url}: language alternates {alternates} != {expected}')
            if other not in expected_pages:
                errors.append(f'{url}: counterpart {other} missing from seo.json')

        # JSON-LD local validity and required nodes.
        if not doc.scripts:
            errors.append(f'{url}: JSON-LD missing')
            continue
        for index, script in enumerate(doc.scripts):
            if script.get('type') != 'application/ld+json':
                continue
            try:
                data = json.loads(script.get('text', ''))
            except ValueError as error:
                errors.append(f'{url}: invalid JSON-LD #{index}: {error}')
                continue
            for node in walk_nodes(data):
                bad = FORBIDDEN_KEYS.intersection(node)
                if bad:
                    errors.append(f'{url}: forbidden unstructured-data keys {sorted(bad)}')
            top_nodes = data.get('@graph', []) if isinstance(data, dict) else []
            all_nodes = list(walk_nodes(data))
            if not any(node.get('@type') == 'Organization' and node.get('name') == 'Agutroil'
                       and node.get('url') for node in all_nodes):
                errors.append(f'{url}: Organization with name and URL missing')
            if not any(node.get('@type') == 'Person' and node.get('name') == 'Anton Deister'
                       for node in all_nodes):
                errors.append(f'{url}: Person for the developer missing')
            if url not in ('/', '/en/'):
                if not any(node.get('@type') == 'BreadcrumbList' and node.get('itemListElement')
                           for node in top_nodes):
                    errors.append(f'{url}: BreadcrumbList missing for subpage')
            if url in ('/', '/en/'):
                fattora = [node for node in all_nodes if node.get('@type') == 'SoftwareApplication'
                           and node.get('name') == 'Faltora']
                if not fattora:
                    errors.append(f'{url}: Faltora SoftwareApplication missing')
                for app in fattora:
                    if app.get('softwareVersion') != versions:
                        errors.append(f'{url}: Faltora softwareVersion != {versions}')
                    counts = count_properties(app, 'de' if url == '/' else 'en')
                    if not counts['ok']:
                        errors.append(f'{url}: Faltora additionalProperty mismatch: {counts["actual"]}')
                if not any(node.get('@type') == 'ProfilePage' for node in top_nodes):
                    errors.append(f'{url}: ProfilePage missing')
            if url.startswith('/projekte/') or url.startswith('/en/projects/'):
                if url in ('/projekte/', '/en/projects/'):
                    collection = next((node for node in top_nodes
                                       if node.get('@type') == 'CollectionPage'), None)
                    if not collection:
                        errors.append(f'{url}: CollectionPage missing')
                    else:
                        item_list = collection.get('mainEntity', {})
                        if item_list.get('@type') != 'ItemList' or item_list.get('numberOfItems') != len(
                                load_projects()['projects']):
                            errors.append(f'{url}: project ItemList does not match projects.json')
                if '/faltora/' in url:
                    app = next((node for node in top_nodes
                                if node.get('@type') == 'SoftwareApplication'
                                and node.get('name') == 'Faltora'), None)
                    if not app:
                        errors.append(f'{url}: Faltora SoftwareApplication missing')
                    else:
                        if app.get('softwareVersion') != versions:
                            errors.append(f'{url}: Faltora softwareVersion != {versions}')
                        counts = count_properties(app, 'de' if url.startswith('/projekte/') else 'en')
                        if not counts['ok']:
                            errors.append(f'{url}: Faltora additionalProperty mismatch: {counts["actual"]}')
            if url.startswith('/changelog/') or url.startswith('/en/changelog/'):
                collection = next((node for node in top_nodes
                                   if node.get('@type') == 'CollectionPage'), None)
                if not collection:
                    errors.append(f'{url}: CollectionPage missing')
                else:
                    about = collection.get('about', {})
                    if about.get('name') != 'Faltora' or about.get('softwareVersion') != versions:
                        errors.append(f'{url}: changelog SoftwareApplication version mismatch')
                    counts = count_properties(about, 'de' if url.startswith('/changelog/') else 'en')
                    if not counts['ok']:
                        errors.append(f'{url}: changelog additionalProperty mismatch: {counts["actual"]}')
            archive_like = {'/neuigkeiten/', '/en/news/', '/neuigkeiten/verlauf/', '/en/news/timeline/'}
            if ('/neuigkeiten/' in url or '/news/' in url) and url not in archive_like:
                if not any(node.get('@type') == 'NewsArticle' for node in top_nodes):
                    errors.append(f'{url}: NewsArticle missing')

    # Explicit mutual check for each complete language pair.
    for url in sorted(expected_pages):
        if url not in PAIRS or url in EXEMPT_LANGUAGES:
            continue
        other = PAIRS[url]
        if is_english(url):
            de_url, en_url = other, url
        else:
            de_url, en_url = url, other
        expected = {'de': [BASE + de_url], 'en': [BASE + en_url], 'x-default': [BASE + de_url]}
        if link_alternates(texts.get(other, '')) != expected:
            errors.append(f'{url}: counterpart {other} does not point back mutually')

    if len(set(actual_titles.values())) != len(actual_titles):
        errors.append('Duplicate titles among the checked pages')
    if len(set(actual_descriptions.values())) != len(actual_descriptions):
        errors.append('Duplicate descriptions among the checked pages')

    # Sitemap: URLs, language alternates and file comparison.
    sitemap = ET.parse(ROOT / 'sitemap.xml').getroot()
    urls = [node.text for node in sitemap.findall('.//{*}loc')]
    sitemap_urls = set(urls)
    if len(urls) != len(sitemap_urls):
        errors.append('Duplicate sitemap URLs')
    if sitemap_urls != indexable:
        missing = sorted(indexable - sitemap_urls)
        extra = sorted(sitemap_urls - indexable)
        errors.append(f'Sitemap does not match indexable canonicals (missing={missing}, extra={extra})')
    for url_node in sitemap.findall('.//{*}url'):
        loc = url_node.findtext('{*}loc')
        if urlsplit(loc).fragment:
            errors.append(f'Sitemap URL has fragment: {loc}')
        alternates = {}
        for link in url_node.findall('{http://www.w3.org/1999/xhtml}link'):
            if link.get('rel') != 'alternate':
                errors.append(f'Sitemap alternate without rel=alternate: {loc}')
            alternates[link.get('hreflang')] = link.get('href')
        if set(alternates) != {'de', 'en', 'x-default'}:
            errors.append(f'Sitemap entry has incomplete alternates: {loc}')
        for lang, href in alternates.items():
            if href not in sitemap_urls:
                errors.append(f'Sitemap alternate target missing: {loc} -> {href}')
        if len(set(alternates.values())) > 2 or alternates.get('x-default') != alternates.get('de'):
            errors.append(f'Sitemap alternates are not reciprocal: {loc}')
    if len(sitemap_urls) != len(indexable):
        errors.append(f'Sitemap count {len(sitemap_urls)} != indexable page count {len(indexable)}')
    if all(url in PAIRS for url in indexable):
        for target in indexable:
            other = PAIRS[target]
            if BASE + other not in indexable:
                errors.append(f'Indexable language counterpart missing: {target}')
    robots = (ROOT / 'robots.txt').read_text(encoding='utf-8')
    if 'User-agent: *' not in robots or not re.search(r'^Allow:\s*/\s*$', robots, re.M):
        errors.append('robots.txt must allow crawling')
    if f'Sitemap: {BASE}/sitemap.xml' not in robots:
        errors.append('robots.txt must reference the sitemap')

    # Feeds parse as RSS and are linked from at least one page.
    feeds = [
        '/neuigkeiten/feed.xml', '/en/news/feed.xml',
        '/changelog/changelog.xml', '/en/changelog/changelog.xml',
        '/projekte/feed.xml', '/en/projects/feed.xml',
    ]
    valid_feeds = 0
    for feed in feeds:
        path = ROOT / feed.lstrip('/')
        if not path.is_file():
            errors.append(f'Feed missing: {feed}')
            continue
        try:
            rss = ET.parse(path).getroot()
        except ET.ParseError as error:
            errors.append(f'Feed invalid: {feed}: {error}')
            continue
        if rss.tag != 'rss' or rss.find('channel') is None:
            errors.append(f'Feed root/channel invalid: {feed}')
            continue
        if BASE + feed not in ''.join(texts.values()):
            errors.append(f'Feed is not linked from any page: {feed}')
            continue
        valid_feeds += 1

    # Homepage identity, social preview card and Person image reachability.
    expected_person_image = BASE + '/assets/anton-deister-profile.webp'
    expected_meta_image = BASE + '/assets/anton-deister-social-1200x630.webp'
    social_card = ROOT / 'assets/anton-deister-social-1200x630.webp'
    social_card_avif = ROOT / 'assets/anton-deister-social-1200x630.avif'
    if not social_card.is_file():
        errors.append(f'Social preview card missing: {social_card.relative_to(ROOT)}')
    else:
        if image_size(social_card) != (1200, 630):
            errors.append(f'Social preview card must be 1200x630, found {image_size(social_card)}')
        if social_card.stat().st_size <= 40000:
            errors.append(f'Social preview card must be over 40000 bytes, found {social_card.stat().st_size}')
    if not social_card_avif.is_file():
        errors.append(f'Social preview AVIF missing: {social_card_avif.relative_to(ROOT)}')
    else:
        if image_size(social_card_avif) != (1200, 630):
            errors.append(f'Social preview AVIF must be 1200x630, found {image_size(social_card_avif)}')
        if social_card.is_file() and social_card.stat().st_size + social_card_avif.stat().st_size > 120000:
            errors.append('Social preview WebP and AVIF must stay under 120000 bytes together')
    image_types = {'.webp': 'image/webp', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg',
                   '.png': 'image/png', '.avif': 'image/avif'}
    for url in sorted(expected_pages):
        doc = documents.get(url)
        if not doc:
            continue
        for key in ('og:image', 'twitter:image'):
            values = doc.meta.get(key, [])
            if len(values) != 1:
                errors.append(f'{url}: missing/duplicate {key}')
                continue
            ref = values[0]
            if not ref.startswith(BASE + '/assets/'):
                errors.append(f'{url}: {key} is not an absolute local asset URL: {ref}')
                continue
            path = ROOT / ref[len(BASE) + 1:]
            if not path.is_file():
                errors.append(f'{url}: {key} target missing: {ref}')
                continue
            width, height = image_size(path)
            if doc.meta.get('og:image:width') != [str(width)] or doc.meta.get('og:image:height') != [str(height)]:
                errors.append(f'{url}: og:image width/height does not match {ref} ({width}x{height})')
            expected_type = image_types.get(path.suffix.lower())
            if expected_type and doc.meta.get('og:image:type') != [expected_type]:
                errors.append(f'{url}: og:image:type must be {expected_type}')
        if not ' '.join(doc.meta.get('og:image:alt', [])).strip():
            errors.append(f'{url}: og:image:alt missing')

    for url in ('/', '/en/'):
        doc = documents.get(url)
        if not doc:
            errors.append(f'{url}: homepage missing for identity check')
            continue
        title = meta.get(url, {}).get('title', '')
        description = meta.get(url, {}).get('description', '')
        if 'Anton Deister' not in title:
            errors.append(f'{url}: title must name Anton Deister')
        if 'Anton Deister' not in description:
            errors.append(f'{url}: description must name Anton Deister')
        for key in ('og:image', 'twitter:image'):
            values = doc.meta.get(key, [])
            if len(values) != 1:
                errors.append(f'{url}: missing/duplicate {key}')
                continue
            ref = values[0]
            if ref != expected_meta_image:
                errors.append(f'{url}: {key} must use Anton Deister image {expected_meta_image}, found {ref}')
            if not ref.startswith(BASE + '/'):
                errors.append(f'{url}: {key} is not a local site URL: {ref}')
                continue
            path = ROOT / ref[len(BASE) + 1:]
            if not path.is_file():
                errors.append(f'{url}: {key} target missing: {ref}')
        og_image = (doc.meta.get('og:image') or [''])[0]
        if og_image.startswith(BASE + '/'):
            path = ROOT / og_image[len(BASE) + 1:]
            if path.is_file():
                width, height = image_size(path)
                if doc.meta.get('og:image:width') != [str(width)] or doc.meta.get('og:image:height') != [str(height)]:
                    errors.append(f'{url}: og:image width/height does not match {og_image} ({width}x{height})')
        if 'Anton Deister' not in ' '.join(doc.meta.get('og:image:alt', [])):
            errors.append(f'{url}: og:image:alt must name Anton Deister')
        graph = []
        for script in doc.scripts:
            if script.get('type') != 'application/ld+json':
                continue
            try:
                graph.extend(walk_nodes(json.loads(script.get('text', ''))))
            except ValueError:
                continue
        person = next((node for node in graph if node.get('@type') == 'Person' and node.get('name') == 'Anton Deister'), None)
        if not person:
            errors.append(f'{url}: Person Anton Deister missing for image check')
        else:
            image = person.get('image', '')
            if isinstance(image, dict):
                image = image.get('url', '')
            if image != expected_person_image:
                errors.append(f'{url}: Person.image must be {expected_person_image}, found {image}')
            elif not (ROOT / image[len(BASE) + 1:]).is_file():
                errors.append(f'{url}: Person.image target missing: {image}')
            for key in ('jobTitle', 'sameAs'):
                if not person.get(key):
                    errors.append(f'{url}: Person.{key} missing')
        if not any(node.get('@type') == 'ProfilePage' for node in graph):
            errors.append(f'{url}: ProfilePage missing for identity check')

    summary = {
        'pages_checked': len(documents),
        'unique_titles': len(set(actual_titles.values())),
        'unique_descriptions': len(set(actual_descriptions.values())),
        'title_lengths': f'{min(map(len, actual_titles.values()))}-{max(map(len, actual_titles.values()))}',
        'description_lengths': f'{min(map(len, actual_descriptions.values()))}-{max(map(len, actual_descriptions.values()))}',
        'indexable_pages': len(indexable),
        'sitemap_urls': len(sitemap_urls),
        'language_pairs_checked': len(PAIRS) // 2,
        'feeds_valid': valid_feeds,
    }
    return summary, errors


def main() -> int:
    summary, errors = audit()
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    if errors:
        print('\n'.join('FEHLER: ' + error for error in errors))
        return 1
    print('SEO-Prüfung bestanden.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
