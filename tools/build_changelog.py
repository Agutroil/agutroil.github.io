#!/usr/bin/env python3
"""Build the bilingual Faltora changelog and portfolio version pages, feeds and sitemap data."""
from __future__ import annotations

import argparse

from datetime import date, datetime, time, timezone
from email.utils import format_datetime
from html import escape
import json
import xml.etree.ElementTree as ET

from site_assets import ROOT, image_size
from site_content import (changelog_anchor, changelog_feed_url, changelog_url,
                          load_changelog, news_url, portfolio_version, seo_for, sorted_news)
from site_layout import footer
from site_structured import faltora_application, organization, person, website
from build_projects import projects_index_url
from feed_xsl import feed_stylesheet

BASE = 'https://agutroil.github.io'
PREVIEW = '/assets/anton-deister-social-1200x630.webp'
ATOM = 'http://www.w3.org/2005/Atom'
ET.register_namespace('atom', ATOM)
TYPE_LABELS = {
    'feature': {'de': 'Erweiterung', 'en': 'Enhancement'},
    'fix': {'de': 'Fehlerbehebung', 'en': 'Bug fix'},
}


def _clean(text: str) -> str:
    return '\n'.join(line.rstrip() for line in text.splitlines())


def _compact(text: str) -> str:
    return '\n'.join(line.strip() for line in text.splitlines() if line.strip())


def _rfc822(value: str) -> str:
    return format_datetime(datetime.combine(date.fromisoformat(value), time(0), tzinfo=timezone.utc), usegmt=True)


def _type_label(entry_type: str, locale: str) -> str:
    return TYPE_LABELS[entry_type][locale]


def _head(locale: str, title: str, description: str, path: str, counterpart: str,
          og_type: str, image: str, image_width: int, image_height: int, structured_data: dict) -> str:
    german = locale == 'de'
    canonical = BASE + path
    de_url = path if german else counterpart
    en_url = counterpart if german else path
    og_locale = 'de_DE' if german else 'en_US'
    feed_title = 'Agutroil – Faltora-Changelog' if german else 'Agutroil – Faltora changelog'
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
    <link rel="alternate" type="application/rss+xml" title="{escape(feed_title, quote=True)}" href="{BASE + changelog_feed_url(locale)}" />
    <link rel="icon" type="image/png" sizes="32x32" href="/assets/gold-star-32.png" />
    <link rel="apple-touch-icon" sizes="180x180" href="/assets/gold-star-180.png" />
    <meta property="og:site_name" content="Agutroil" />
    <meta property="og:type" content="{og_type}" />
    <meta property="og:locale" content="{og_locale}" />
    <meta property="og:title" content="{escape(title, quote=True)}" />
    <meta property="og:description" content="{escape(description, quote=True)}" />
    <meta property="og:url" content="{canonical}" />
    <meta property="og:image" content="{BASE + image}" />
    <meta property="og:image:width" content="{image_width}" />
    <meta property="og:image:height" content="{image_height}" />
    <meta property="og:image:type" content="{'image/webp' if image.endswith('.webp') else 'image/jpeg'}" />
    <meta property="og:image:alt" content="{escape(title, quote=True)}" />
    <meta name="twitter:card" content="summary_large_image" />
    <meta name="twitter:title" content="{escape(title, quote=True)}" />
    <meta name="twitter:description" content="{escape(description, quote=True)}" />
    <meta name="twitter:image" content="{BASE + image}" />
    <script type="application/ld+json">
{json.dumps(structured_data, ensure_ascii=False, indent=2)}
    </script>
    <link rel="stylesheet" href="/assets/night.min.css?v=898b262b3e26" />
    <link rel="stylesheet" href="/assets/breeze.min.css?v=fbdcd6f02066" />
    <link rel="stylesheet" href="/assets/footer-links.min.css?v=9d987a062b" />
    <link rel="stylesheet" href="/assets/news.min.css?v=f7f8a3b4a1" />
    <link rel="stylesheet" href="/assets/changelog.min.css?v=9246ebf4a7" />
    <script defer src="/assets/portfolio.js?v=1f51475201"></script>
    <script defer src="/assets/changelog.js?v=1ac351fb9d70"></script>
  </head>'''


def _header(locale: str, de_url: str, en_url: str, changelog_path: str) -> str:
    german = locale == 'de'
    home = '/' if german else '/en/'
    label = 'Hauptnavigation' if german else 'Main navigation'
    lang_label = 'Sprache' if german else 'Language'
    skip = 'Zum Inhalt' if german else 'Skip to content'
    de_current = ' aria-current="page"' if german else ''
    en_current = '' if german else ' aria-current="page"'
    changelog = changelog_url(locale)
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
          ><a href="{changelog_path}" aria-current="page">Changelog</a
          ><a class="outline" href="https://github.com/Agutroil">GitHub ↗︎</a>
        </nav>
      </div>
    </header>'''


def _shell(locale: str, title: str, description: str, path: str, counterpart: str,
           og_type: str, image: str, image_width: int, image_height: int,
           structured_data: dict, main: str) -> str:
    german = locale == 'de'
    de_url = path if german else counterpart
    en_url = counterpart if german else path
    head = _head(locale, title, description, path, counterpart, og_type, image, image_width, image_height,
                 structured_data)
    from rss_panel import rss_head
    head = rss_head(head, main)
    foot = footer(locale)
    return _compact(head + '\n' + _header(locale, de_url, en_url, path) + '\n    <main id="main" tabindex="-1">\n' + main +
                    '\n    </main>\n' + foot.rstrip() + '\n  </body>\n</html>') + '\n'


def _search_text(entry: dict, locale: str) -> str:
    chunks = [entry['version'], entry['date'], entry['type'], _type_label(entry['type'], locale),
              entry['summary'][locale], *entry['changes'][locale]]
    if entry.get('news'):
        titles = {item['id']: item[locale]['title'] for item in sorted_news()}
        chunks.extend(titles.get(news_id, '') for news_id in entry['news'])
    return ' '.join(chunks).lower()


def _news_links(entry: dict, locale: str) -> str:
    if not entry.get('news'):
        return ''
    german = locale == 'de'
    by_id = {item['id']: item for item in sorted_news()}
    label = 'Zur Meldung' if german else 'Related news'
    links = []
    for news_id in entry['news']:
        item = by_id.get(news_id)
        if item:
            links.append(f'<a href="{news_url(news_id, locale)}">{escape(item[locale]["title"])}</a>')
    return f'        <p class="changelog-news"><strong>{label}:</strong> ' + ' · '.join(links) + '</p>'

def _render_entry(entry: dict, locale: str, open_entry: bool) -> str:
    german = locale == 'de'
    anchor = changelog_anchor(entry['version'])
    summary = entry['summary'][locale]
    changes = '\n'.join(f'            <li>{escape(item)}</li>' for item in entry['changes'][locale])
    changes_title = 'Wichtigste Änderungen' if german else 'Key changes'
    type_label = _type_label(entry['type'], locale)
    open_attr = ' open=""' if open_entry else ''
    search = escape(_search_text(entry, locale), quote=True)
    news = _news_links(entry, locale)
    return f'''        <article class="changelog-entry" aria-labelledby="{anchor}-version" data-type="{entry['type']}" data-year="{entry['date'][:4]}" data-search="{search}">
          <details class="changelog-details" id="{anchor}"{open_attr}>
            <summary>
              <span class="changelog-version" id="{anchor}-version">Faltora {escape(entry['version'])}</span>
              <time datetime="{escape(entry['date'])}">{escape(entry['date'])}</time>
              <span class="changelog-type type-{entry['type']}">{escape(type_label)}</span>
              <span class="changelog-summary-text">{escape(summary)}</span>
            </summary>
            <div class="changelog-body">
              <p class="changelog-changes-title"><strong>{changes_title}</strong></p>
              <ul class="changelog-changes">
{changes}
              </ul>
{news}
            </div>
          </details>
        </article>'''


def _page(locale: str) -> str:
    german = locale == 'de'
    entries = load_changelog()['entries']
    path = changelog_url(locale)
    counterpart = changelog_url('en' if german else 'de')
    latest = entries[0]
    metadata = seo_for(path)
    title = metadata['title']
    description = metadata['description']
    heading = 'Changelog'
    intro = (
        'Alle belegten Faltora-Versionen im Überblick. '
        'Neueste zuerst; Einträge lassen sich aufklappen.' if german else
        'All documented Faltora versions at a glance. '
        'Newest first; entries can be expanded.')
    types = list(TYPE_LABELS)
    years = sorted({entry['date'][:4] for entry in entries}, reverse=True)
    all_types = 'Alle Typen' if german else 'All types'
    all_years = 'Alle Jahre' if german else 'All years'
    type_options = ''.join(f'<option value="{key}">{escape(_type_label(key, locale))}</option>' for key in types)
    year_options = ''.join(f'<option value="{year}">{escape(year)}</option>' for year in years)
    search_label = 'Suche' if german else 'Search'
    search_placeholder = 'Version, Stichwort oder Änderung suchen …' if german else 'Search version, keyword or change …'
    type_label = 'Typ' if german else 'Type'
    year_label = 'Jahr' if german else 'Year'
    reset_label = 'Zurücksetzen' if german else 'Reset'
    count_text = f'{len(entries)} Versionen' if german else f'{len(entries)} versions'
    empty_text = ('Keine Einträge passen zu den gewählten Filtern. Setze die Filter zurück oder ändere die Suche.'
                  if german else
                  'No entries match the selected filters. Reset the filters or change the search.')
    feed_label = 'RSS-Feed' if german else 'RSS feed'
    jump_label = 'Sprungmarken' if german else 'Jump links'
    filters = f'''        <form class="news-filters changelog-filters" id="changelog-filters" method="get" action="{path}" aria-label="{'Changelog filtern' if german else 'Filter changelog'}">
          <div class="news-filter-field">
            <label for="changelog-search">{search_label}</label>
            <input type="search" id="changelog-search" name="q" autocomplete="off" aria-controls="changelog-list" aria-describedby="changelog-count changelog-empty" placeholder="{escape(search_placeholder, quote=True)}" />
          </div>
          <div class="news-filter-field">
            <label for="changelog-type">{type_label}</label>
            <select id="changelog-type" name="type" aria-describedby="changelog-count changelog-empty">
              <option value="">{all_types}</option>
              {type_options}
            </select>
          </div>
          <div class="news-filter-field">
            <label for="changelog-year">{year_label}</label>
            <select id="changelog-year" name="year" aria-describedby="changelog-count changelog-empty">
              <option value="">{all_years}</option>
              {year_options}
            </select>
          </div>
          <div class="news-filter-actions">
            <button type="button" class="outline" id="changelog-reset">{reset_label}</button>
          </div>
        </form>
        <p class="news-count" id="changelog-count" role="status" aria-live="polite" aria-atomic="true">{count_text}</p>
        <p class="news-empty" id="changelog-empty" role="status" aria-live="polite" hidden="">{empty_text}</p>'''
    majors = []
    for entry in entries:
        major = entry['version'].split('.')[0]
        if major not in majors:
            majors.append(major)
    jump_links = ''.join(
        f'<a class="outline" href="#major-{major}">Faltora {escape(major)}.x</a>' for major in majors)
    sections = []
    for major in majors:
        major_entries = [entry for entry in entries if entry['version'].split('.')[0] == major]
        rendered = '\n'.join(_render_entry(entry, locale, entry is latest) for entry in major_entries)
        sections.append(f'''        <section class="changelog-major" id="major-{major}" aria-labelledby="major-{major}-title">
          <h2 id="major-{major}-title">Faltora {escape(major)}.x</h2>
          <div class="changelog-entries">
{rendered}
          </div>
        </section>''')
    main = f'''      <section class="wrap news-page changelog-page" id="changelog" tabindex="-1">
        <p class="label">Agutroil · Changelog</p>
        <h1>{heading}</h1>
        <p class="lead">{intro}</p>
        <nav class="news-nav" aria-label="Changelog-Navigation">
          <a class="outline" href="{changelog_feed_url(locale)}">{feed_label}</a>
          <a class="outline" href="{'/neuigkeiten/' if german else '/en/news/'}">{'Neuigkeiten' if german else 'News'}</a>
        </nav>
{filters}
        <nav class="timeline-nav changelog-jump-nav" aria-label="{jump_label}">
          {jump_links}
        </nav>
        <div id="changelog-list">
{chr(10).join(sections)}
        </div>
      </section>'''
    item_list = {
        '@type': 'ItemList',
        'numberOfItems': len(entries),
        'itemListElement': [
            {'@type': 'ListItem', 'position': index, 'name': f'Faltora {entry["version"]}',
             'url': BASE + path + '#' + changelog_anchor(entry['version'])}
            for index, entry in enumerate(entries, 1)
        ],
    }
    structured = {
        '@context': 'https://schema.org',
        '@graph': [
            organization(), person(), website(locale),
            {'@type': 'CollectionPage', 'name': title, 'url': BASE + path, 'description': description,
             'inLanguage': locale,
             'isPartOf': {'@type': 'WebSite', '@id': BASE + '/#website', 'name': 'Agutroil',
                          'url': BASE + '/', 'version': portfolio_version(),
                          'author': {'@id': BASE + '/#person'},
                          'publisher': {'@id': BASE + '/#organization'}},
             'about': faltora_application(locale, description, version=latest['version'],
                                          release_notes=BASE + path),
             'mainEntity': item_list},
            {'@type': 'BreadcrumbList', 'itemListElement': [
                {'@type': 'ListItem', 'position': 1, 'name': 'Startseite' if german else 'Home',
                 'item': BASE + ('/' if german else '/en/')},
                {'@type': 'ListItem', 'position': 2, 'name': heading, 'item': BASE + path},
            ]},
        ],
    }
    image, width, height = PREVIEW, *image_size(ROOT / PREVIEW.lstrip('/'))
    return _shell(locale, title, description, path, counterpart, 'website', image, width, height, structured, main)


def _feed(locale: str) -> str:
    german = locale == 'de'
    entries = load_changelog()['entries']
    rss = ET.Element('rss', {'version': '2.0'})
    channel = ET.SubElement(rss, 'channel')
    ET.SubElement(channel, 'title').text = 'Agutroil – Faltora-Changelog' if german else 'Agutroil – Faltora changelog'
    ET.SubElement(channel, 'link').text = BASE + changelog_url(locale)
    ET.SubElement(channel, f'{{{ATOM}}}link', {'href': BASE + changelog_feed_url(locale), 'rel': 'self',
                                               'type': 'application/rss+xml'})
    ET.SubElement(channel, 'description').text = (
        f'Faltora-Changelog mit {len(entries)} belegten Versionen.'
        if german else
        f'Faltora changelog with {len(entries)} documented versions.')
    ET.SubElement(channel, 'language').text = 'de-DE' if german else 'en'
    ET.SubElement(channel, 'lastBuildDate').text = _rfc822(entries[0]['date'])
    for entry in entries:
        summary = entry['summary'][locale]
        changes = entry['changes'][locale]
        link = BASE + changelog_url(locale) + '#' + changelog_anchor(entry['version'])
        item = ET.SubElement(channel, 'item')
        ET.SubElement(item, 'title').text = f'Faltora {entry["version"]} – {summary}'
        ET.SubElement(item, 'link').text = link
        guid = ET.SubElement(item, 'guid', {'isPermaLink': 'true'})
        guid.text = link
        ET.SubElement(item, 'pubDate').text = _rfc822(entry['date'])
        ET.SubElement(item, 'description').text = summary + ' ' + ' '.join(changes)
        ET.SubElement(item, 'category').text = 'Faltora'
        ET.SubElement(item, 'category').text = _type_label(entry['type'], locale)
    ET.indent(rss, space='  ')
    return feed_stylesheet('<?xml version="1.0" encoding="utf-8"?>\n' + ET.tostring(rss, encoding='unicode') + '\n')


def changelog_paths() -> list[str]:
    return [changelog_url('de'), changelog_url('en')]


def sitemap_entries() -> list[dict]:
    latest = load_changelog()['entries'][0]['date']
    entries = []
    for locale in ('de', 'en'):
        de_path = changelog_url('de')
        en_path = changelog_url('en')
        path = changelog_url(locale)
        entries.append({
            'loc': BASE + path,
            'lastmod': latest,
            'alternates': {'de': BASE + de_path, 'en': BASE + en_path, 'x-default': BASE + de_path},
        })
    return entries


def build_outputs() -> dict:
    outputs = {}
    for locale in ('de', 'en'):
        outputs[ROOT / changelog_url(locale).lstrip('/') / 'index.html'] = _page(locale)
        outputs[ROOT / changelog_feed_url(locale).lstrip('/')] = _feed(locale)
    return outputs


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='Fail if generated output differs; write nothing.')
    args = parser.parse_args()
    outputs = build_outputs()
    changed = [path for path, content in outputs.items()
               if not path.exists() or path.read_text() != content]
    if args.check:
        if changed:
            print('Generated output differs: ' + ', '.join(str(p.relative_to(ROOT)) for p in changed))
            raise SystemExit(1)
        print(f'Changelog pages current ({len(outputs)} files).')
        return
    for path, content in outputs.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    print(f'Changelog pages: {len(outputs)} built from tools/content/changelog.json.')


if __name__ == '__main__':
    main()
