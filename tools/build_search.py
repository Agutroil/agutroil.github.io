#!/usr/bin/env python3
"""Build the static search index and the bilingual search pages without JavaScript."""
from __future__ import annotations

import argparse
from hashlib import sha256
from html import escape
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import sys
import unicodedata

from build_projects import projects_index_url
from site_assets import ROOT, image_size
from site_content import (changelog_current_url, feed_url, load_portfolio_version,
                          portfolio_version, seo_for)
from site_layout import footer
from site_structured import organization, person, website

BASE = 'https://agutroil.github.io'
SEARCH_PAGES = {'de': '/suche/', 'en': '/en/search/'}
INDEX_PATH = '/assets/search-index.json'
CSS_PATH = '/assets/search.min.css'
JS_PATH = '/assets/search.js'
PREVIEW = '/assets/preview.jpg'
GITHUB_DOCS = 'https://github.com/Agutroil/agutroil.github.io/blob/main/'
PUBLIC_ROUTES = {'/', '/en/', '/impressum.html', '/datenschutz.html', '/legal-notice.html', '/privacy.html'}
SKIP_TAGS = {'script', 'style', 'svg', 'noscript', 'template', 'form', 'dialog'}
FILTER_LANGUAGES = ('de', 'en')
FILTER_AREAS = ('projects', 'changelog', 'news', 'pages')
FILTER_TYPES = ('page', 'version', 'gallery')
FILTER_LABELS = {
    'de': {
        'lang': {'de': 'Deutsch', 'en': 'Englisch'},
        'area': {'projects': 'Projekte', 'changelog': 'Changelog', 'news': 'Neuigkeiten', 'pages': 'Seiten'},
        'type': {'page': 'Seite', 'version': 'Version', 'gallery': 'Bildergalerie'},
    },
    'en': {
        'lang': {'de': 'German', 'en': 'English'},
        'area': {'projects': 'Projects', 'changelog': 'Changelog', 'news': 'News', 'pages': 'Pages'},
        'type': {'page': 'Page', 'version': 'Version', 'gallery': 'Image gallery'},
    },
}


def entry_area(entry: dict) -> str:
    category = entry.get('category', '')
    if category in ('Projekte', 'Projects', 'Projekt', 'Project'):
        return 'projects'
    if category == 'Changelog':
        return 'changelog'
    if category in ('Neuigkeiten', 'News', 'Beitrag', 'Article', 'Verlauf', 'Timeline'):
        return 'news'
    return 'pages'


def entry_type(entry: dict) -> str:
    if entry_area(entry) == 'changelog' and str(entry.get('anchor', '')).startswith('v'):
        return 'version'
    if str(entry.get('anchor', '')) == 'screenshots-title':
        return 'gallery'
    return 'page'


def entry_matches_filters(entry: dict, languages: tuple[str, ...] | list[str] = (),
                          areas: tuple[str, ...] | list[str] = (),
                          types: tuple[str, ...] | list[str] = ()) -> bool:
    if languages and entry.get('language') not in languages:
        return False
    if areas and entry_area(entry) not in areas:
        return False
    if types and entry_type(entry) not in types:
        return False
    return True


def filter_counts(entries: list[dict]) -> dict[str, dict[str, int]]:
    counts = {
        'lang': {value: 0 for value in FILTER_LANGUAGES},
        'area': {value: 0 for value in FILTER_AREAS},
        'type': {value: 0 for value in FILTER_TYPES},
    }
    for entry in entries:
        counts['lang'][entry['language']] += 1
        counts['area'][entry_area(entry)] += 1
        counts['type'][entry_type(entry)] += 1
    return counts


def fold_text(value: str) -> str:
    """Normalize case, umlauts and ß for search matching."""
    value = str(value or '').lower().replace('ß', 'ss')
    value = unicodedata.normalize('NFKD', value)
    value = ''.join(char for char in value if not unicodedata.combining(char))
    return re.sub(r'\s+', ' ', value).strip()


def terms_of(query: str) -> list[str]:
    return [term for term in fold_text(query).split(' ') if term]


def term_matches(haystack: str, term: str) -> bool:
    return re.search(r'(?:^|[^a-z0-9])' + re.escape(term), haystack) is not None


def entry_matches(entry: dict, query: str) -> bool:
    terms = terms_of(query)
    if not terms:
        return True
    haystack = fold_text(' '.join(str(entry.get(key, '')) for key in
                                 ('title', 'heading', 'description', 'excerpt', 'text', 'category')))
    return all(term_matches(haystack, term) for term in terms)


def sanitize_text(value: str) -> str:
    value = str(value or '')
    value = re.sub(r'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}', '', value)
    value = re.sub(r'/home/[^\s<>"\']+', '', value)
    value = re.sub(r'(?i)sprint[ -]?(?:2[7-9]|3[01])\b', 'Sprint', value)
    value = re.sub(r'(?i)Portfolio\s+1\.\d+(?:\.\d+)?', 'Portfolio', value)
    return re.sub(r'\s+', ' ', value).strip()


def excerpt(value: str, limit: int = 220) -> str:
    text = re.sub(r'\s+', ' ', value or '').strip()
    if len(text) <= limit:
        return text
    cut = text[:limit]
    if ' ' in cut:
        cut = cut[:cut.rfind(' ')]
    return cut.rstrip(' ,;:') + '…'


def slugify(value: str) -> str:
    value = value.strip().lower()
    value = re.sub(r'[^\w\s-]', '', value)
    value = re.sub(r'\s+', '-', value)
    return value.strip('-') or 'dokumentation'


class Node:
    __slots__ = ('tag', 'attrs', 'children', 'parent')

    def __init__(self, tag: str, attrs: dict[str, str], parent: 'Node | None' = None):
        self.tag = tag
        self.attrs = attrs
        self.children: list[Node | str] = []
        self.parent = parent


class TreeParser(HTMLParser):
    VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'param', 'source', 'track', 'wbr'}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = Node('document', {})
        self.stack = [self.root]

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        node = Node(tag, {key: value or '' for key, value in attrs}, self.stack[-1])
        self.stack[-1].children.append(node)
        if tag not in self.VOID:
            self.stack.append(node)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        node = Node(tag, {key: value or '' for key, value in attrs}, self.stack[-1])
        self.stack[-1].children.append(node)

    def handle_endtag(self, tag: str) -> None:
        for index in range(len(self.stack) - 1, 0, -1):
            if self.stack[index].tag == tag:
                del self.stack[index:]
                break

    def handle_data(self, data: str) -> None:
        if data:
            self.stack[-1].children.append(data)


def parse_html(html: str) -> Node:
    parser = TreeParser()
    parser.feed(html)
    parser.close()
    return parser.root


def walk(node: Node):
    for child in node.children:
        if isinstance(child, Node):
            yield child
            yield from walk(child)


def text_content(node: Node | None) -> str:
    if node is None:
        return ''

    def collect(current: Node | str) -> list[str]:
        if isinstance(current, str):
            return [current]
        if current.tag in SKIP_TAGS or current.attrs.get('aria-hidden') == 'true' or 'hidden' in current.attrs:
            return []
        parts: list[str] = []
        if current.tag == 'img' and current.attrs.get('alt'):
            parts.append(' ' + current.attrs['alt'] + ' ')
        for child in current.children:
            parts.extend(collect(child))
        if current.tag in {'p', 'li', 'h1', 'h2', 'h3', 'h4', 'div', 'section', 'article', 'tr', 'dd', 'dt', 'summary', 'details', 'figcaption', 'br'}:
            return [' ' + ' '.join(parts) + ' ']
        return parts

    return re.sub(r'\s+', ' ', ' '.join(collect(node))).strip()


def find_all(node: Node, tag: str | None = None, cls: str | None = None) -> list[Node]:
    result = []
    for item in walk(node):
        if tag and item.tag != tag:
            continue
        if cls and cls not in item.attrs.get('class', '').split():
            continue
        result.append(item)
    return result


def first(node: Node, tag: str | None = None, cls: str | None = None) -> Node | None:
    items = find_all(node, tag, cls)
    return items[0] if items else None


def by_id(root: Node, target: str) -> Node | None:
    for item in walk(root):
        if item.attrs.get('id') == target:
            return item
    return None


def route_for(relative: str) -> str:
    if relative == 'index.html':
        return '/'
    if relative.endswith('/index.html'):
        return '/' + relative[:-len('index.html')]
    return '/' + relative


def include_route(route: str) -> bool:
    if route in PUBLIC_ROUTES:
        return True
    if route.startswith('/projekte/') or route.startswith('/en/projects/'):
        return True
    if route in ('/changelog/', '/en/changelog/'):
        return True
    if route.startswith('/neuigkeiten/') or route.startswith('/en/news/'):
        return True
    return False


def language_for(route: str) -> str:
    return 'en' if route.startswith('/en/') or route in ('/legal-notice.html', '/privacy.html') else 'de'


def category_key(route: str) -> str:
    if route in ('/', '/en/'):
        return 'home'
    if route in ('/projekte/', '/en/projects/'):
        return 'projects'
    if route.startswith('/projekte/') or route.startswith('/en/projects/'):
        return 'project'
    if route in ('/changelog/', '/en/changelog/'):
        return 'changelog'
    if route in ('/neuigkeiten/', '/en/news/'):
        return 'news'
    if route in ('/neuigkeiten/verlauf/', '/en/news/timeline/'):
        return 'timeline'
    if route.startswith('/neuigkeiten/') or route.startswith('/en/news/'):
        return 'article'
    if route in ('/impressum.html', '/legal-notice.html'):
        return 'imprint'
    return 'privacy'


CATEGORY = {
    'home': {'de': 'Startseite', 'en': 'Home'},
    'projects': {'de': 'Projekte', 'en': 'Projects'},
    'project': {'de': 'Projekt', 'en': 'Project'},
    'changelog': {'de': 'Changelog', 'en': 'Changelog'},
    'news': {'de': 'Neuigkeiten', 'en': 'News'},
    'article': {'de': 'Beitrag', 'en': 'Article'},
    'timeline': {'de': 'Verlauf', 'en': 'Timeline'},
    'docs': {'de': 'Dokumentation', 'en': 'Documentation'},
    'imprint': {'de': 'Impressum', 'en': 'Legal notice'},
    'privacy': {'de': 'Datenschutz', 'en': 'Privacy'},
}


def stable_id(*parts: str) -> str:
    return sha256('|'.join(parts).encode()).hexdigest()[:12]


def make_entry(*, path: str, language: str, category_key_name: str, title: str,
               heading: str, description: str, text: str, anchor: str) -> dict | None:
    clean_text = sanitize_text(text)
    clean_heading = sanitize_text(heading)
    clean_title = sanitize_text(title) or clean_heading
    clean_anchor = anchor.strip()
    if not clean_text or not clean_title or not clean_anchor:
        return None
    clean_description = sanitize_text(description) or excerpt(clean_text, 180)
    category = CATEGORY[category_key_name][language]
    url = path if path.startswith('http') else f'{path}#{clean_anchor}'
    if path.startswith('http'):
        url = f'{path}#{clean_anchor}'
    return {
        'id': stable_id(url, clean_title, clean_heading),
        'title': clean_title,
        'description': clean_description,
        'heading': clean_heading or clean_title,
        'excerpt': excerpt(clean_text),
        'text': clean_text,
        'category': category,
        'language': language,
        'url': url,
        'anchor': clean_anchor,
    }


def extract_page(route: str, html: str) -> list[dict]:
    tree = parse_html(html)
    language = language_for(route)
    key = category_key(route)
    title_node = first(tree, 'title')
    page_title = text_content(title_node)
    description_node = next((node for node in walk(tree) if node.tag == 'meta' and node.attrs.get('name') == 'description'), None)
    page_description = sanitize_text(description_node.attrs.get('content', '')) if description_node else ''
    main = first(tree, 'main') or first(tree, 'body') or tree
    h1_node = first(main, 'h1') or first(tree, 'h1')
    h1 = text_content(h1_node)
    entries: list[dict] = []

    def add(*, entry_title: str, heading: str, description: str, text: str, anchor: str) -> None:
        entry = make_entry(path=route, language=language, category_key_name=key,
                           title=entry_title, heading=heading, description=description,
                           text=text, anchor=anchor)
        if entry:
            entries.append(entry)

    if key == 'home':
        sections = [node for node in find_all(main, 'section') if node.attrs.get('id')]
        for section in sections:
            section_id = section.attrs['id']
            heading_node = first(section, 'h1') or first(section, 'h2') or first(section, 'h3')
            heading = text_content(heading_node) or section_id
            add(entry_title=heading, heading=heading, description=page_description,
                text=text_content(section), anchor=section_id)
        if not entries:
            add(entry_title=page_title, heading=h1, description=page_description,
                text=text_content(main), anchor=main.attrs.get('id', 'main'))
        return entries

    if key == 'projects':
        section = next((node for node in find_all(main, 'section') if node.attrs.get('id')), main)
        anchor = section.attrs.get('id', main.attrs.get('id', 'main'))
        add(entry_title=page_title, heading=h1, description=page_description,
            text=text_content(main), anchor=anchor)
        return entries

    if key == 'project':
        hero_anchor = h1_node.attrs.get('id', 'main') if h1_node else main.attrs.get('id', 'main')
        lead = first(main, 'p', 'lead') or first(main, 'p')
        add(entry_title=page_title, heading=h1, description=page_description,
            text=text_content(lead) or text_content(main), anchor=hero_anchor)
        known_ids = {node.attrs['id'] for node in walk(main) if node.attrs.get('id')}
        for section in find_all(main, 'section'):
            target = section.attrs.get('aria-labelledby') or section.attrs.get('id')
            if not target or target not in known_ids:
                continue
            target_node = by_id(main, target)
            heading = text_content(target_node) or text_content(first(section, 'h2')) or target
            title_text = f'{h1}: {heading}' if h1 else heading
            add(entry_title=title_text, heading=heading, description=page_description,
                text=text_content(section), anchor=target)
        return entries

    if key == 'changelog':
        anchor = 'changelog' if by_id(main, 'changelog') else main.attrs.get('id', 'main')
        lead = first(main, 'p', 'lead') or first(main, 'p')
        add(entry_title=page_title, heading=h1, description=page_description,
            text=(h1 + ' ' + text_content(lead)).strip(), anchor=anchor)
        for article in find_all(main, 'article', 'changelog-entry'):
            details = next((node for node in walk(article) if node.tag == 'details' and node.attrs.get('id')), None)
            if not details:
                continue
            entry_anchor = details.attrs['id']
            version_node = first(article, None, 'changelog-version') or first(article, 'h2')
            version = text_content(version_node) or entry_anchor
            summary_node = first(article, None, 'changelog-summary-text') or first(article, 'p')
            summary = text_content(summary_node) or page_description
            add(entry_title=version, heading=version, description=summary,
                text=text_content(article), anchor=entry_anchor)
        return entries

    if key == 'news':
        anchor = 'neuigkeiten' if by_id(main, 'neuigkeiten') else main.attrs.get('id', 'main')
        add(entry_title=page_title, heading=h1, description=page_description,
            text=text_content(main), anchor=anchor)
        return entries

    if key == 'article':
        anchor = h1_node.attrs.get('id', main.attrs.get('id', 'main')) if h1_node else main.attrs.get('id', 'main')
        add(entry_title=h1 or page_title, heading=h1, description=page_description,
            text=text_content(main), anchor=anchor)
        return entries

    if key == 'timeline':
        anchor = 'neuigkeiten' if by_id(main, 'neuigkeiten') else main.attrs.get('id', 'main')
        lead = first(main, 'p', 'lead') or first(main, 'p')
        add(entry_title=page_title, heading=h1, description=page_description,
            text=(h1 + ' ' + text_content(lead)).strip(), anchor=anchor)
        for section in find_all(main, 'section', 'timeline-year'):
            section_id = section.attrs.get('id')
            if not section_id:
                continue
            year_heading = text_content(first(section, 'h2')) or section_id
            prefix = 'Entwicklungsverlauf' if language == 'de' else 'Development timeline'
            add(entry_title=f'{prefix} {year_heading}', heading=year_heading,
                description=page_description, text=text_content(section), anchor=section_id)
        return entries

    add(entry_title=page_title, heading=h1, description=page_description,
        text=text_content(main), anchor=main.attrs.get('id', 'main'))
    return entries


def markdown_text(value: str) -> str:
    value = re.sub(r'```.*?```', lambda match: match.group(0).replace('```', ' '), value, flags=re.S)
    value = re.sub(r'`([^`]+)`', r'\1', value)
    value = re.sub(r'!\[([^\]]*)\]\([^)]+\)', r'\1', value)
    value = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', value)
    value = re.sub(r'^\s{0,3}#{1,6}\s*', '', value, flags=re.M)
    value = re.sub(r'^\s*[-*+]\s+', '', value, flags=re.M)
    value = re.sub(r'^\s*\d+\.\s+', '', value, flags=re.M)
    value = re.sub(r'\|', ' ', value)
    value = re.sub(r'[*_>#]+', ' ', value)
    return sanitize_text(value)


def extract_docs() -> list[dict]:
    entries = []
    # The manual test protocol is an internal working document, not a public site page.
    files = [ROOT / 'README.md', *sorted(path for path in (ROOT / 'docs').glob('*.md')
                                          if path.name != 'PRUEFPROTOKOLL.md')]
    for path in files:
        if not path.exists():
            continue
        raw = path.read_text(encoding='utf-8')
        relative = path.relative_to(ROOT).as_posix()
        heading_match = re.search(r'^\s*#\s+(.+?)\s*$', raw, flags=re.M)
        title = heading_match.group(1).strip() if heading_match else path.stem
        description = ''
        for block in re.split(r'\n\s*\n', raw):
            stripped = block.strip()
            if not stripped or stripped.startswith('#') or stripped.startswith('```') or stripped.startswith('|'):
                continue
            description = markdown_text(stripped)
            if description:
                break
        language = 'de' if path.name == 'README.md' else 'en'
        anchor = slugify(title)
        url = GITHUB_DOCS + relative
        entry = make_entry(path=url, language=language, category_key_name='docs',
                           title=title, heading=title, description=description,
                           text=markdown_text(raw), anchor=anchor)
        if entry:
            entries.append(entry)
    return entries


def collect_entries(page_outputs: dict[Path, str] | None = None) -> list[dict]:
    pages: dict[str, str] = {}
    if page_outputs is None:
        for file in ROOT.rglob('*.html'):
            relative = file.relative_to(ROOT).as_posix()
            if relative.startswith(('.git/', 'tools/', 'Nythara/', 'docs/')) or relative in {'suche/index.html', 'en/search/index.html'}:
                continue
            route = route_for(relative)
            if include_route(route):
                pages[route] = file.read_text(encoding='utf-8')
    else:
        for path, html in page_outputs.items():
            if not str(path).endswith('.html'):
                continue
            try:
                relative = Path(path).resolve().relative_to(ROOT.resolve()).as_posix()
            except ValueError:
                continue
            route = route_for(relative)
            if include_route(route):
                pages[route] = html
    entries: list[dict] = []
    seen: set[str] = set()
    for route in sorted(pages):
        for entry in extract_page(route, pages[route]):
            if entry['url'] in seen:
                continue
            seen.add(entry['url'])
            entries.append(entry)
    entries.extend(extract_docs())
    entries.sort(key=lambda entry: (fold_text(entry['title']), entry['language'], entry['url']))
    return entries


def _file_revision(path: str) -> str:
    return sha256((ROOT / path.lstrip('/')).read_bytes()).hexdigest()[:10]


def sitemap_entries() -> list[dict]:
    lastmod = load_portfolio_version()['history'][-1]['date']
    de_path, en_path = SEARCH_PAGES['de'], SEARCH_PAGES['en']
    alternates = {'de': BASE + de_path, 'en': BASE + en_path, 'x-default': BASE + de_path}
    return [
        {'loc': BASE + de_path, 'lastmod': lastmod, 'alternates': alternates},
        {'loc': BASE + en_path, 'lastmod': lastmod, 'alternates': alternates},
    ]


def _letter_key(entry: dict) -> str:
    title = fold_text(entry['title'] or entry['heading'])
    first_char = title[:1]
    if first_char in 'abcdefghijklmnopqrstuvwxyz':
        return first_char
    return 'ziffern'


def _head(locale: str, title: str, description: str, path: str, counterpart: str,
          structured_data: dict, index_revision: str) -> str:
    german = locale == 'de'
    canonical = BASE + path
    de_url = path if german else counterpart
    en_url = counterpart if german else path
    og_locale = 'de_DE' if german else 'en_US'
    feed_title = 'Agutroil – Neuigkeiten' if german else 'Agutroil – News'
    width, height = image_size(ROOT / PREVIEW.lstrip('/'))
    return f'''<!doctype html>
<html lang="{locale}">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>{escape(title)}</title>
    <meta name="description" content="{escape(description, quote=True)}" />
    <meta name="author" content="Anton Deister" />
    <meta name="theme-color" content="#c9edff" />
    <meta name="robots" content="index, follow" />
    <link rel="canonical" href="{canonical}" />
    <link rel="alternate" hreflang="de" href="{BASE + de_url}" />
    <link rel="alternate" hreflang="en" href="{BASE + en_url}" />
    <link rel="alternate" hreflang="x-default" href="{BASE + de_url}" />
    <link rel="alternate" type="application/rss+xml" title="{escape(feed_title, quote=True)}" href="{BASE + feed_url(locale)}" />
    <link rel="icon" type="image/png" sizes="32x32" href="/assets/gold-star-32.png" />
    <link rel="apple-touch-icon" sizes="180x180" href="/assets/gold-star-180.png" />
    <meta property="og:site_name" content="Agutroil" />
    <meta property="og:type" content="website" />
    <meta property="og:locale" content="{og_locale}" />
    <meta property="og:title" content="{escape(title, quote=True)}" />
    <meta property="og:description" content="{escape(description, quote=True)}" />
    <meta property="og:url" content="{canonical}" />
    <meta property="og:image" content="{BASE + PREVIEW}" />
    <meta property="og:image:width" content="{width}" />
    <meta property="og:image:height" content="{height}" />
    <meta property="og:image:alt" content="{escape(title, quote=True)}" />
    <meta name="twitter:card" content="summary_large_image" />
    <meta name="twitter:title" content="{escape(title, quote=True)}" />
    <meta name="twitter:description" content="{escape(description, quote=True)}" />
    <meta name="twitter:image" content="{BASE + PREVIEW}" />
    <script type="application/ld+json">
{json.dumps(structured_data, ensure_ascii=False, indent=2)}
    </script>
    <link rel="stylesheet" href="/assets/night.min.css?v={_file_revision('/assets/night.min.css')}" />
    <link rel="stylesheet" href="/assets/breeze.min.css?v={_file_revision('/assets/breeze.min.css')}" />
    <link rel="stylesheet" href="/assets/footer-links.min.css?v={_file_revision('/assets/footer-links.min.css')}" />
    <link rel="stylesheet" href="{CSS_PATH}?v={_file_revision(CSS_PATH)}" />
    <script defer src="/assets/portfolio.js?v={_file_revision('/assets/portfolio.js')}"></script>
    <script defer src="{JS_PATH}?v={_file_revision(JS_PATH)}"></script>
  </head>'''


def _header(locale: str, de_url: str, en_url: str, current_path: str) -> str:
    german = locale == 'de'
    home = '/' if german else '/en/'
    label = 'Hauptnavigation' if german else 'Main navigation'
    lang_label = 'Sprache' if german else 'Language'
    skip = 'Zum Inhalt' if german else 'Skip to content'
    de_current = ' aria-current="page"' if german else ''
    en_current = '' if german else ' aria-current="page"'
    search_url = SEARCH_PAGES[locale]
    search_current = ' aria-current="page"' if current_path == search_url else ''
    return f'''  <body id="top" class="sky">
    <a class="skip" href="#main">{skip}</a>
    <header>
      <div class="wrap bar">
        <div class="languages" role="group" aria-label="{lang_label}">
          <a lang="de" hreflang="de" href="{de_url}" aria-label="Deutsch"{de_current}>Deutsch</a>
          <a lang="en" hreflang="en" href="{en_url}" aria-label="English"{en_current}>English</a>
        </div>
        <button id="menu-toggle" aria-expanded="false" aria-controls="nav-links" hidden="" type="button">{'Menü' if german else 'Menu'}</button>
        <nav id="nav-links" aria-label="{label}">
          <a href="{home}">{'Startseite' if german else 'Home'}</a
          ><a href="{projects_index_url(locale)}">{'Projekte' if german else 'Projects'}</a
          ><a href="{home}#technologien">{'Technologien' if german else 'Tech stack'}</a
          ><a href="{home}#faq">FAQ</a
          ><a href="{changelog_current_url(locale)}">Changelog</a
          ><a href="{search_url}"{search_current}>{'Suche' if german else 'Search'}</a
          ><a class="outline" href="https://github.com/Agutroil">GitHub ↗︎</a>
        </nav>
      </div>
    </header>'''


def _fallback_markup(entries: list[dict], locale: str) -> str:
    german = locale == 'de'
    letters = list('abcdefghijklmnopqrstuvwxyz') + ['ziffern']
    grouped: dict[str, list[dict]] = {letter: [] for letter in letters}
    for entry in entries:
        grouped[_letter_key(entry)].append(entry)
    nav_items = []
    for letter in letters:
        label = '0–9' if letter == 'ziffern' else letter.upper()
        nav_items.append(f'<a href="#{"buchstabe-" + letter if letter != "ziffern" else "ziffern"}">{label}</a>')
    nav_label = 'Alphabetisches Register' if german else 'Alphabetical index'
    index_label = 'Stichwortverzeichnis' if german else 'Index'
    sections = []
    for letter in letters:
        anchor = f'buchstabe-{letter}' if letter != 'ziffern' else 'ziffern'
        section_heading = '0–9' if letter == 'ziffern' else letter.upper()
        items = []
        for entry in grouped[letter]:
            language_label = 'Deutsch' if entry['language'] == 'de' else 'English'
            external = ' rel="noopener"' if entry['url'].startswith('http') else ''
            entry_id = f'eintrag-{entry["id"]}'
            items.append(f'''<article class="search-index-entry" id="{entry_id}">
  <h4><a href="{escape(entry['url'], quote=True)}"{external}>{escape(entry['title'])}</a></h4>
  <p class="search-index-meta"><span class="news-category">{escape(entry['category'])}</span> · <span lang="{entry['language']}">{language_label}</span> · <span>{escape(entry['heading'])}</span></p>
  <p class="search-index-text">{escape(entry['text'])}</p>
</article>''')
        if not items:
            body = f'<p class="search-letter-empty">{"Keine Einträge." if german else "No entries."}</p>'
        else:
            body = '\n'.join(items)
        sections.append(f'''<section class="search-letter" id="{anchor}" aria-labelledby="{anchor}-title">
  <h3 id="{anchor}-title">{section_heading}</h3>
  {body}
</section>''')
    return f'''<section class="search-fallback" id="search-fallback" aria-labelledby="search-fallback-title">
  <h2 id="search-fallback-title">{index_label}</h2>
  <p class="search-index-count">{len(entries)} {'Einträge' if german else 'entries'} · {'durchsuchbar mit der Browser-Suche (Strg+F)' if german else 'searchable with the browser find function (Ctrl+F)'}</p>
  <nav class="search-letter-nav" aria-label="{nav_label}">
    {''.join(nav_items)}
  </nav>
  {''.join(sections)}
</section>'''


def _filters_markup(locale: str, entries: list[dict]) -> str:
    german = locale == 'de'
    labels = FILTER_LABELS[locale]
    counts = filter_counts(entries)
    groups = [
        ('lang', 'Sprache' if german else 'Language', FILTER_LANGUAGES),
        ('area', 'Bereich' if german else 'Area', FILTER_AREAS),
        ('type', 'Typ' if german else 'Type', FILTER_TYPES),
    ]
    fieldsets = []
    for facet, legend, values in groups:
        options = []
        for value in values:
            input_id = f'filter-{facet}-{value}'
            count_value = counts[facet][value]
            unit = ('Treffer' if german else ('result' if count_value == 1 else 'results'))
            aria_label = f'{labels[facet][value]}, {count_value} {unit}'
            options.append(
                f'<label class="filter-option" for="{input_id}">'
                f'<input type="checkbox" id="{input_id}" name="{facet}" value="{value}" '
                f'data-filter="{facet}" data-value="{value}" aria-label="{escape(aria_label, quote=True)}" />'
                f'<span class="filter-box" aria-hidden="true"></span>'
                f'<span class="filter-label">{labels[facet][value]}</span>'
                f'<span class="filter-separator visually-hidden">, </span>'
                f'<span class="filter-count"><span class="filter-count-number" '
                f'data-count-for="{facet}:{value}">{count_value}</span>'
                f'<span class="filter-count-unit visually-hidden"> {unit}</span></span>'
                f'</label>'
            )
        fieldsets.append(
            f'<fieldset class="filter-group"><legend>{legend}</legend>'
            f'<div class="filter-options">{"".join(options)}</div></fieldset>'
        )
    summary = 'Filter' if german else 'Filters'
    active = '0 aktiv' if german else '0 active'
    reset = 'Alle zurücksetzen' if german else 'Reset all'
    return f'''<details class="search-filters" id="search-filters">
          <summary><span class="filters-title">{summary}</span> <span id="filters-active" class="filters-active">{active}</span></summary>
          <div class="filter-groups">{''.join(fieldsets)}<button type="button" id="filters-reset" class="filters-reset" disabled>{reset}</button></div>
        </details>'''


def _keyboard_help_markup(locale: str) -> str:
    german = locale == 'de'
    if german:
        summary = 'Tastatur'
        rows = [
            ('<kbd>/</kbd> oder <kbd>Strg</kbd>+<kbd>K</kbd>', 'Fokus ins Suchfeld'),
            ('<kbd>Esc</kbd>', 'Eingabe leeren und Vorschläge schließen'),
            ('<kbd>Pfeil unten</kbd> / <kbd>Pfeil oben</kbd>', 'Treffer auswählen'),
            ('<kbd>Enter</kbd>', 'Gewählten Treffer öffnen'),
        ]
    else:
        summary = 'Keyboard'
        rows = [
            ('<kbd>/</kbd> or <kbd>Ctrl</kbd>+<kbd>K</kbd>', 'Focus the search field'),
            ('<kbd>Esc</kbd>', 'Clear the input and close suggestions'),
            ('<kbd>Arrow down</kbd> / <kbd>Arrow up</kbd>', 'Choose a result'),
            ('<kbd>Enter</kbd>', 'Open the selected result'),
        ]
    items = ''.join(f'<div><dt>{keys}</dt><dd>{description}</dd></div>'
                    for keys, description in rows)
    return f'''<details class="search-help" id="keyboard-help">
          <summary>{summary}</summary>
          <dl class="search-help-list">{items}</dl>
        </details>'''


def _noscript_markup(locale: str) -> str:
    german = locale == 'de'
    links = [
        ('/' if german else '/en/', 'Startseite' if german else 'Home'),
        ('/projekte/' if german else '/en/projects/', 'Projekte' if german else 'Projects'),
        ('/changelog/' if german else '/en/changelog/', 'Changelog'),
        ('/neuigkeiten/' if german else '/en/news/', 'Neuigkeiten' if german else 'News'),
    ]
    items = ''.join(f'<li><a href="{href}">{label}</a></li>' for href, label in links)
    if german:
        text = ('JavaScript ist nicht aktiv. Die Filter und die Sofortsuche brauchen JavaScript. '
                'Nutze die Bereiche unten oder durchsuche den vollständigen Index mit der Browser-Suche (Strg+F). '
                'Die Sprungmarken führen zu den Anfangsbuchstaben.')
    else:
        text = ('JavaScript is not active. The filters and instant search need JavaScript. '
                'Use the areas below or search the full index with the browser find function (Ctrl+F). '
                'The jump links lead to the starting letters.')
    return (f'<noscript><div class="search-noscript"><p>{text}</p>'
            f'<ul class="search-noscript-links">{items}</ul></div></noscript>')


def render_search_page(locale: str, entries: list[dict], index_revision: str) -> str:
    german = locale == 'de'
    path = SEARCH_PAGES[locale]
    counterpart = SEARCH_PAGES['en' if german else 'de']
    metadata = seo_for(path)
    title = metadata['title']
    description = metadata['description']
    page_url = BASE + path
    structured_data = {
        '@context': 'https://schema.org',
        '@graph': [
            organization(),
            person(),
            website(locale),
            {
                '@type': 'SearchResultsPage',
                '@id': page_url + '#page',
                'name': title,
                'url': page_url,
                'description': description,
                'inLanguage': locale,
                'isPartOf': {'@id': BASE + '/#website'},
                'about': {'@id': BASE + '/#person'},
            },
            {
                '@type': 'BreadcrumbList',
                'itemListElement': [
                    {'@type': 'ListItem', 'position': 1, 'name': 'Startseite' if german else 'Home',
                     'item': BASE + ('/' if german else '/en/')},
                    {'@type': 'ListItem', 'position': 2, 'name': 'Suche' if german else 'Search',
                     'item': page_url},
                ],
            },
        ],
    }
    head = _head(locale, title, description, path, counterpart, structured_data, index_revision)
    if german:
        main = f'''    <main id="main" tabindex="-1">
      <section class="wrap search-page" aria-labelledby="search-title">
        <p class="label">Agutroil · Suche</p>
        <h1 id="search-title">Suche</h1>
        <p class="lead">Durchsuche die ganze Portfolio-Website nach Projekten, Faltora, Neuigkeiten, Changelog, Technologien und Rechtstexten. Die Suche findet Wörter und Wortanfänge, unabhängig von Groß- und Kleinschreibung sowie Umlauten und ß.</p>
        <form class="search-form" id="search-form" method="get" action="{path}" role="search" aria-label="Website durchsuchen" data-index-url="{INDEX_PATH}?v={index_revision}">
          <div class="search-field">
            <label for="search-input">Suchbegriff</label>
            <input id="search-input" name="q" type="search" autocomplete="off" placeholder="Suchbegriff eingeben …" aria-controls="search-results" aria-describedby="search-hint" aria-keyshortcuts="/ Control+K" />
            <button id="search-submit" class="primary" type="submit">Suchen</button>
          </div>
          <p class="search-hint" id="search-hint">Tippe einen Begriff ein: Treffer erscheinen sofort. Mit / oder Strg+K springst du ins Suchfeld, mit den Pfeiltasten wählst du Treffer und Enter öffnet sie, Escape leert das Feld und schließt die Vorschläge. Filter lassen sich mehrfach wählen. Ohne JavaScript bleibt der Index unten nutzbar.</p>
          {_keyboard_help_markup(locale)}
          {_filters_markup(locale, entries)}
        </form>
        <div class="search-progress-row">
          <progress id="search-progress" max="100" value="0" aria-label="Suchindex wird geladen">0 %</progress>
          <span id="search-progress-label">Suchindex wird geladen …</span>
        </div>
        <p class="search-status" id="search-status" role="status" aria-live="polite" aria-atomic="true">Suchindex wird geladen …</p>
        <p class="search-empty" id="search-empty" role="status" aria-live="polite" hidden>Keine Treffer.</p>
        <div class="search-results" id="search-results" hidden></div>
        {_noscript_markup(locale)}
{_fallback_markup(entries, locale)}
      </section>
    </main>'''
    else:
        main = f'''    <main id="main" tabindex="-1">
      <section class="wrap search-page" aria-labelledby="search-title">
        <p class="label">Agutroil · Search</p>
        <h1 id="search-title">Search</h1>
        <p class="lead">Search the whole portfolio website for projects, Faltora, news, changelog, technologies and legal pages. The search finds words and word prefixes regardless of letter case, umlauts and ß.</p>
        <form class="search-form" id="search-form" method="get" action="{path}" role="search" aria-label="Search the website" data-index-url="{INDEX_PATH}?v={index_revision}">
          <div class="search-field">
            <label for="search-input">Search term</label>
            <input id="search-input" name="q" type="search" autocomplete="off" placeholder="Enter a search term …" aria-controls="search-results" aria-describedby="search-hint" aria-keyshortcuts="/ Control+K" />
            <button id="search-submit" class="primary" type="submit">Search</button>
          </div>
          <p class="search-hint" id="search-hint">Type a term to see results immediately. Press / or Ctrl+K to jump to the search field, use the arrow keys to choose a result and Enter to open it, Escape clears the field and closes suggestions. Filters accept multiple values. Without JavaScript the index below remains usable.</p>
          {_keyboard_help_markup(locale)}
          {_filters_markup(locale, entries)}
        </form>
        <div class="search-progress-row">
          <progress id="search-progress" max="100" value="0" aria-label="Loading search index">0 %</progress>
          <span id="search-progress-label">Loading search index …</span>
        </div>
        <p class="search-status" id="search-status" role="status" aria-live="polite" aria-atomic="true">Loading search index …</p>
        <p class="search-empty" id="search-empty" role="status" aria-live="polite" hidden>No results.</p>
        <div class="search-results" id="search-results" hidden></div>
        {_noscript_markup(locale)}
{_fallback_markup(entries, locale)}
      </section>
    </main>'''
    foot = footer(locale, current='search').rstrip()
    html = '\n'.join([head, _header(locale, '/' if german else '/en/', '/en/' if german else '/', path), main, foot, '  </body>', '</html>']) + '\n'
    return html


def build_outputs(page_outputs: dict[Path, str] | None = None) -> dict[Path, str]:
    entries = collect_entries(page_outputs)
    payload = {
        'schemaVersion': 1,
        'portfolioVersion': portfolio_version(),
        'languages': ['de', 'en'],
        'entries': entries,
    }
    index_text = json.dumps(payload, ensure_ascii=False, separators=(',', ':')) + '\n'
    index_revision = sha256(index_text.encode()).hexdigest()[:10]
    outputs = {
        ROOT / 'assets/search-index.json': index_text,
        ROOT / 'suche/index.html': render_search_page('de', entries, index_revision),
        ROOT / 'en/search/index.html': render_search_page('en', entries, index_revision),
    }
    return outputs


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='Fail if generated output differs; write nothing.')
    args = parser.parse_args()
    outputs = build_outputs()
    if args.check:
        stale = [path for path, text in outputs.items() if not path.exists() or path.read_text(encoding='utf-8') != text]
        if stale:
            print('Search output differs: ' + ', '.join(str(path.relative_to(ROOT)) for path in stale), file=sys.stderr)
            raise SystemExit(1)
        print(f'Search output is current ({len(outputs)} files).')
        return
    for path, text in outputs.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding='utf-8')
    print(f'Built search index and {len(outputs)} output files.')


if __name__ == '__main__':
    main()
