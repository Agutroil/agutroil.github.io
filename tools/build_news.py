#!/usr/bin/env python3
"""Build the bilingual news archive, detail pages, timeline, feeds and sitemap data."""
from __future__ import annotations

import argparse

from datetime import date, datetime, time, timezone
from email.utils import format_datetime
from html import escape
import json
import xml.etree.ElementTree as ET

from site_assets import ROOT, avif_srcset, image_size, responsive_srcset
from site_content import (archive_url, changelog_current_url, changelog_latest_version,
                          changelog_url, feed_url, load_all, load_news, news_url, seo_for,
                          portfolio_version, sorted_news, timeline_url)
from site_layout import footer
from site_structured import organization, person, website
from build_projects import projects_index_url
from feed_xsl import feed_stylesheet

BASE = 'https://agutroil.github.io'
PREVIEW = '/assets/anton-deister-social-1200x630.webp'
ATOM = 'http://www.w3.org/2005/Atom'
ET.register_namespace('atom', ATOM)


def _clean(text: str) -> str:
    return '\n'.join(line.rstrip() for line in text.splitlines())


def _version_line(entry: dict, locale: str) -> str:
    project = escape(entry['project'])
    version = f' · Version {escape(entry["version"])}' if entry.get('version') else ''
    category = f'<span class="news-category">{escape(entry["category"])}</span> · '
    return f'{category}<span>{project}</span>{version}'


def _search_text(entry: dict, locale: str) -> str:
    content = entry[locale]
    parts = [content['title'], content['summary'], entry['category'], entry['project'],
             entry.get('version') or '', entry['date'], *content['body']]
    return ' '.join(parts).lower()


def _image_meta(entry: dict, locale: str) -> tuple[str, int, int]:
    if entry.get('image'):
        src = entry['image'][locale]
        width, height = image_size(ROOT / src.lstrip('/'))
        return src, width, height
    width, height = image_size(ROOT / PREVIEW.lstrip('/'))
    return PREVIEW, width, height


def _card(entry: dict, locale: str, level: str = 'h2', filterable: bool = False, first: bool = False) -> str:
    german = locale == 'de'
    content = entry[locale]
    link = news_url(entry['id'], locale)
    image = ''
    if entry.get('image'):
        src = entry['image'][locale]
        width, height = image_size(ROOT / src.lstrip('/'))
        alt = escape(entry['image']['alt'][locale], quote=True)
        srcset = escape(responsive_srcset(src, (640, 1280)), quote=True)
        avif = avif_srcset(src, (640, 1280))
        sizes = '(max-width: 600px) calc(100vw - 64px), (max-width: 900px) 45vw, 300px'
        source = (f'<source type="image/avif" srcset="{escape(avif, quote=True)}" sizes="{sizes}" />'
                  if avif else '')
        loading = 'loading="lazy"'
        image = (f'<a class="news-image" href="{link}"><picture>{source}<img src="{escape(src)}" srcset="{srcset}" '
                 f'sizes="{sizes}" width="{width}" height="{height}" style="aspect-ratio: {width} / {height}" {loading} decoding="async" alt="{alt}" />'
                 f'</picture></a>')
    more = 'Weiterlesen' if german else 'Read more'
    attrs = ''
    if filterable:
        attrs = (f' data-category="{escape(entry["category"], quote=True)}"'
                 f' data-project="{escape(entry["project"], quote=True)}"'
                 f' data-year="{escape(entry["date"][:4], quote=True)}"'
                 f' data-search="{escape(_search_text(entry, locale), quote=True)}"')
    return f'''        <article class="news-card"{attrs}>
          <p class="news-meta"><time datetime="{escape(entry['date'])}">{escape(entry['date'])}</time> · {_version_line(entry, locale)}</p>
          <{level}><a href="{link}">{escape(content['title'])}</a></{level}>
          <p>{escape(content['summary'])}</p>
          {image}
          <a class="news-more" href="{link}">{more}<span class="visually-hidden">: {escape(content['title'])}</span> →</a>
        </article>'''


def render_home_news(locale: str) -> str:
    german = locale == 'de'
    entries = sorted_news()[:2]
    heading = 'Aktuelles aus meiner Entwicklung' if german else 'Latest news from my development'
    label = 'Neuigkeiten' if german else 'News'
    archive = archive_url(locale)
    cards = [_card(entry, locale, level='h3') for entry in entries]
    archive_label = 'Alle Meldungen im Archiv' if german else 'All news in the archive'
    current_faltora = changelog_latest_version()
    changelog_label = (f'Changelog zu Faltora {current_faltora}' if german else
                       f'Changelog for Faltora {current_faltora}')
    return _clean(f'''      <section class="wrap news-home" id="neuigkeiten" tabindex="-1">
        <p class="label">{label}</p>
        <h2>{heading}</h2>
        <div class="news-grid">
{chr(10).join(cards)}
        </div>
        <p class="news-archive"><a class="outline" href="{archive}">{archive_label} →</a>
          <a class="outline" href="{changelog_current_url(locale)}">{changelog_label} →</a></p>
      </section>''')


def _head(locale: str, title: str, description: str, path: str, counterpart: str,
          og_type: str, image: str, image_width: int, image_height: int, structured_data: dict) -> str:
    german = locale == 'de'
    canonical = BASE + path
    de_url = path if german else counterpart
    en_url = counterpart if german else path
    og_locale = 'de_DE' if german else 'en_US'
    feed_title = 'Agutroil – Neuigkeiten' if german else 'Agutroil – News'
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
    <script defer src="/assets/portfolio.js?v=1f51475201"></script>
    <script defer src="/assets/news.js?v=16fe9f566d44"></script>
  </head>'''


def _header(locale: str, de_url: str, en_url: str) -> str:
    german = locale == 'de'
    home = '/' if german else '/en/'
    label = 'Hauptnavigation' if german else 'Main navigation'
    lang_label = 'Sprache' if german else 'Language'
    skip = 'Zum Inhalt' if german else 'Skip to content'
    de_current = ' aria-current="page"' if german else ''
    en_current = '' if german else ' aria-current="page"'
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
    return _clean(head + '\n' + _header(locale, de_url, en_url) + '\n    <main id="main" tabindex="-1">\n' + main +
                   '\n    </main>\n' + foot.rstrip() + '\n  </body>\n</html>') + '\n'


def _news_nav(locale: str, current: str) -> str:
    german = locale == 'de'
    archive = archive_url(locale)
    timeline = timeline_url(locale)
    feed = feed_url(locale)
    items = []
    if current != 'archive':
        items.append(f'<a class="outline" href="{archive}">{"Archiv" if german else "Archive"}</a>')
    if current != 'timeline':
        items.append(f'<a class="outline" href="{timeline}">{"Entwicklungsverlauf" if german else "Development timeline"}</a>')
    items.append(f'<a class="outline" href="{changelog_current_url(locale)}">{"Changelog" if german else "Changelog"}</a>')
    items.append(f'<a class="outline" href="{feed}">{"RSS-Feed" if german else "RSS feed"}</a>')
    label = 'Neuigkeiten-Navigation' if german else 'News navigation'
    return f'        <nav class="news-nav" aria-label="{label}">\n          ' + '\n          '.join(items) + '\n        </nav>'


def _websites_node() -> dict:
    return {'@type': 'WebSite', 'name': 'Agutroil', 'url': BASE + '/',
            'version': portfolio_version()}


def _archive(locale: str) -> str:
    german = locale == 'de'
    path = archive_url(locale)
    counterpart = archive_url('en' if german else 'de')
    metadata = seo_for(path)
    title = metadata['title']
    description = metadata['description']
    heading = 'Neuigkeiten' if german else 'News'
    intro = ('Meldungen aus meiner Entwicklung, neueste zuerst. Filtere nach Kategorie, Projekt, Jahr oder Suche.'
             if german else
             'News from my development, newest first. Filter by category, project, year or search.')
    entries = sorted_news()
    categories = load_news()['categories']
    projects = sorted({entry['project'] for entry in entries})
    years = sorted({entry['date'][:4] for entry in entries}, reverse=True)
    category_options = ''.join(f'<option value="{escape(item, quote=True)}">{escape(item)}</option>' for item in categories)
    project_options = ''.join(f'<option value="{escape(item, quote=True)}">{escape(item)}</option>' for item in projects)
    year_options = ''.join(f'<option value="{escape(item, quote=True)}">{escape(item)}</option>' for item in years)
    all_categories = 'Alle Kategorien' if german else 'All categories'
    all_projects = 'Alle Projekte' if german else 'All projects'
    all_years = 'Alle Jahre' if german else 'All years'
    search_label = 'Suche' if german else 'Search'
    search_placeholder = 'Meldungen durchsuchen …' if german else 'Search news …'
    category_label = 'Kategorie' if german else 'Category'
    project_label = 'Projekt' if german else 'Project'
    year_label = 'Jahr' if german else 'Year'
    reset_label = 'Zurücksetzen' if german else 'Reset'
    count_text = f'{len(entries)} Meldungen' if german else f'{len(entries)} news items'
    empty_text = ('Keine Meldungen passen zu den gewählten Filtern. Setze die Filter zurück oder ändere die Suche.'
                  if german else
                  'No news items match the selected filters. Reset the filters or change the search.')
    filters = f'''        <form class="news-filters" id="news-filters" method="get" action="{path}" aria-label="{'Neuigkeiten filtern' if german else 'Filter news'}">
          <div class="news-filter-field">
            <label for="news-search">{search_label}</label>
            <input type="search" id="news-search" name="q" autocomplete="off" aria-controls="news-list" aria-describedby="news-count news-empty" placeholder="{escape(search_placeholder, quote=True)}" />
          </div>
          <div class="news-filter-field">
            <label for="news-category">{category_label}</label>
            <select id="news-category" name="category" aria-describedby="news-count news-empty">
              <option value="">{all_categories}</option>
              {category_options}
            </select>
          </div>
          <div class="news-filter-field">
            <label for="news-project">{project_label}</label>
            <select id="news-project" name="project" aria-describedby="news-count news-empty">
              <option value="">{all_projects}</option>
              {project_options}
            </select>
          </div>
          <div class="news-filter-field">
            <label for="news-year">{year_label}</label>
            <select id="news-year" name="year" aria-describedby="news-count news-empty">
              <option value="">{all_years}</option>
              {year_options}
            </select>
          </div>
          <div class="news-filter-actions">
            <button type="button" class="outline" id="news-reset">{reset_label}</button>
          </div>
        </form>
        <p class="news-count" id="news-count" role="status" aria-live="polite" aria-atomic="true">{count_text}</p>
        <p class="news-empty" id="news-empty" role="status" aria-live="polite" hidden="">{empty_text}</p>'''
    cards = [_card(entry, locale, level='h2', filterable=True, first=index == 0)
             for index, entry in enumerate(entries)]
    back = '← Zur Startseite' if german else '← Back to home'
    home = '/' if german else '/en/'
    main = f'''      <section class="wrap news-page" id="neuigkeiten" tabindex="-1">
        <p class="label">Agutroil</p>
        <h1>{heading}</h1>
        <p class="lead">{intro}</p>
{_news_nav(locale, 'archive')}
{filters}
        <div class="news-grid news-archive-grid" id="news-list">
{chr(10).join(cards)}
        </div>
        <p class="news-back"><a class="outline" href="{home}">{back}</a></p>
      </section>'''
    structured = {
        '@context': 'https://schema.org',
        '@graph': [
            organization(), person(), website(locale),
            {'@type': 'CollectionPage', 'name': title, 'url': BASE + path, 'description': description,
             'inLanguage': locale, 'isPartOf': _websites_node(),
             'hasPart': [
                 {'@type': 'NewsArticle', 'headline': entry[locale]['title'],
                  'datePublished': entry['date'], 'url': BASE + news_url(entry['id'], locale),
                  'articleSection': entry['category'], 'inLanguage': locale}
                 for entry in entries
             ]},
            {'@type': 'BreadcrumbList', 'itemListElement': [
                {'@type': 'ListItem', 'position': 1, 'name': 'Startseite' if german else 'Home', 'item': BASE + ('/' if german else '/en/')},
                {'@type': 'ListItem', 'position': 2, 'name': heading, 'item': BASE + path},
            ]},
        ],
    }
    image, width, height = PREVIEW, *image_size(ROOT / PREVIEW.lstrip('/'))
    return _shell(locale, title, description, path, counterpart, 'website', image, width, height, structured, main)


def _timeline(locale: str) -> str:
    german = locale == 'de'
    path = timeline_url(locale)
    counterpart = timeline_url('en' if german else 'de')
    metadata = seo_for(path)
    title = metadata['title']
    description = metadata['description']
    heading = 'Entwicklungsverlauf' if german else 'Development timeline'
    intro = ('Alle Meldungen nach Datum als Zeitlinie, neueste zuerst, ohne JavaScript lesbar.'
             if german else
             'All news by date as a timeline, newest first, readable without JavaScript.')
    entries = sorted_news()
    years: dict[str, list[dict]] = {}
    for entry in entries:
        years.setdefault(entry['date'][:4], []).append(entry)
    sorted_years = sorted(years, reverse=True)
    prefix = 'jahr' if german else 'year'
    jump_links = ''.join(
        f'<a class="outline" href="#{prefix}-{year}">{escape(year)}</a>' for year in sorted_years)
    jump_label = 'Jahres-Sprungmarken' if german else 'Year jump links'
    more = 'Weiterlesen' if german else 'Read more'
    sections = []
    for year in sorted_years:
        anchor = f'{prefix}-{year}'
        items = []
        for entry in years[year]:
            content = entry[locale]
            link = news_url(entry['id'], locale)
            items.append(f'''          <li class="timeline-entry">
            <p class="news-meta"><time datetime="{escape(entry['date'])}">{escape(entry['date'])}</time> · {_version_line(entry, locale)}</p>
            <h3><a href="{link}">{escape(content['title'])}</a></h3>
            <p>{escape(content['summary'])}</p>
            <a class="news-more" href="{link}">{more}<span class="visually-hidden">: {escape(content['title'])}</span> →</a>
          </li>''')
        sections.append(f'''        <section class="timeline-year" id="{anchor}" aria-labelledby="{anchor}-title">
          <h2 id="{anchor}-title">{escape(year)}</h2>
          <ol class="timeline-list">
{chr(10).join(items)}
          </ol>
        </section>''')
    back = '← Alle Meldungen' if german else '← All news'
    main = f'''      <section class="wrap news-page timeline-page" id="neuigkeiten" tabindex="-1">
        <p class="label">Agutroil</p>
        <h1>{heading}</h1>
        <p class="lead">{intro}</p>
{_news_nav(locale, 'timeline')}
        <nav class="timeline-nav" aria-label="{jump_label}">
          {jump_links}
        </nav>
        <div class="timeline">
{chr(10).join(sections)}
        </div>
        <p class="news-back"><a class="outline" href="{archive_url(locale)}">{back}</a></p>
      </section>'''
    structured = {
        '@context': 'https://schema.org',
        '@graph': [
            organization(), person(), website(locale),
            {'@type': 'CollectionPage', 'name': title, 'url': BASE + path, 'description': description,
             'inLanguage': locale, 'isPartOf': _websites_node(),
             'hasPart': [
                 {'@type': 'NewsArticle', 'headline': entry[locale]['title'],
                  'datePublished': entry['date'], 'url': BASE + news_url(entry['id'], locale),
                  'inLanguage': locale}
                 for entry in entries
             ]},
            {'@type': 'BreadcrumbList', 'itemListElement': [
                {'@type': 'ListItem', 'position': 1, 'name': 'Startseite' if german else 'Home', 'item': BASE + ('/' if german else '/en/')},
                {'@type': 'ListItem', 'position': 2, 'name': 'Neuigkeiten' if german else 'News', 'item': BASE + archive_url(locale)},
                {'@type': 'ListItem', 'position': 3, 'name': heading, 'item': BASE + path},
            ]},
        ],
    }
    image, width, height = PREVIEW, *image_size(ROOT / PREVIEW.lstrip('/'))
    return _shell(locale, title, description, path, counterpart, 'website', image, width, height, structured, main)


def _detail(entry: dict, locale: str) -> str:
    german = locale == 'de'
    content = entry[locale]
    path = news_url(entry['id'], locale)
    counterpart = news_url(entry['id'], 'en' if german else 'de')
    metadata = seo_for(path)
    title = metadata['title']
    description = metadata['description']
    image, width, height = _image_meta(entry, locale)
    image_markup = ''
    if entry.get('image'):
        src = entry['image'][locale]
        img_w, img_h = image_size(ROOT / src.lstrip('/'))
        alt = escape(entry['image']['alt'][locale], quote=True)
        srcset = escape(responsive_srcset(src, (640, 1280)), quote=True)
        avif = avif_srcset(src, (640, 1280))
        sizes = '(max-width: 760px) calc(100vw - 72px), 900px'
        source = (f'<source type="image/avif" srcset="{escape(avif, quote=True)}" sizes="{sizes}" />'
                  if avif else '')
        image_markup = (f'      <figure class="news-figure"><picture>{source}<img src="{escape(src)}" srcset="{srcset}" '
                        f'sizes="{sizes}" width="{img_w}" height="{img_h}" style="aspect-ratio: {img_w} / {img_h}" loading="eager" fetchpriority="high" '
                        f'decoding="async" alt="{alt}" /></picture></figure>\n')
    paragraphs = '\n'.join(f'        <p>{escape(paragraph)}</p>' for paragraph in content['body'])
    archive = archive_url(locale)
    back = '← Alle Meldungen' if german else '← All news'
    main = f'''      <article class="wrap news-page news-detail">
        <p class="label">{escape(entry['project'])}</p>
        <h1>{escape(content['title'])}</h1>
        <p class="news-meta"><time datetime="{escape(entry['date'])}">{escape(entry['date'])}</time> · {_version_line(entry, locale)}</p>
{image_markup}        <div class="news-body">
{paragraphs}
        </div>
        <p class="news-back"><a class="outline" href="{archive}">{back}</a></p>
      </article>'''
    about = {'@type': 'SoftwareApplication', 'name': entry['project']}
    if entry.get('version'):
        about['softwareVersion'] = entry['version']
    structured = {
        '@context': 'https://schema.org',
        '@graph': [
            organization(), person(), website(locale),
            {'@type': 'NewsArticle', 'headline': content['title'], 'description': description,
             'datePublished': entry['date'], 'inLanguage': locale, 'url': BASE + path,
             'mainEntityOfPage': {'@id': BASE + path},
             'articleSection': entry['category'],
             'isPartOf': _websites_node(),
             'author': {'@id': BASE + '/#person'},
             'publisher': {'@id': BASE + '/#organization'},
             'about': about,
             **({'image': [BASE + image]} if entry.get('image') else {})},
            {'@type': 'BreadcrumbList', 'itemListElement': [
                {'@type': 'ListItem', 'position': 1, 'name': 'Startseite' if german else 'Home', 'item': BASE + ('/' if german else '/en/')},
                {'@type': 'ListItem', 'position': 2, 'name': 'Neuigkeiten' if german else 'News', 'item': BASE + archive},
                {'@type': 'ListItem', 'position': 3, 'name': content['title'], 'item': BASE + path},
            ]},
        ],
    }
    return _shell(locale, title, description, path, counterpart, 'article', image, width, height, structured, main)


def _rfc822(value: str) -> str:
    return format_datetime(datetime.combine(date.fromisoformat(value), time(0), tzinfo=timezone.utc), usegmt=True)


def _feed(locale: str) -> str:
    german = locale == 'de'
    entries = sorted_news()
    rss = ET.Element('rss', {'version': '2.0'})
    channel = ET.SubElement(rss, 'channel')
    ET.SubElement(channel, 'title').text = 'Agutroil – Neuigkeiten' if german else 'Agutroil – News'
    ET.SubElement(channel, 'link').text = BASE + archive_url(locale)
    ET.SubElement(channel, f'{{{ATOM}}}link', {'href': BASE + feed_url(locale), 'rel': 'self',
                                               'type': 'application/rss+xml'})
    ET.SubElement(channel, 'description').text = (
        'Meldungen aus der Entwicklung von Anton Deister (Agutroil).' if german else
        'News from the development of Anton Deister (Agutroil).')
    ET.SubElement(channel, 'language').text = 'de-DE' if german else 'en'
    ET.SubElement(channel, 'lastBuildDate').text = _rfc822(entries[0]['date'])
    for entry in entries:
        content = entry[locale]
        link = BASE + news_url(entry['id'], locale)
        item = ET.SubElement(channel, 'item')
        ET.SubElement(item, 'title').text = content['title']
        ET.SubElement(item, 'link').text = link
        guid = ET.SubElement(item, 'guid', {'isPermaLink': 'true'})
        guid.text = link
        ET.SubElement(item, 'pubDate').text = _rfc822(entry['date'])
        ET.SubElement(item, 'description').text = content['summary']
        ET.SubElement(item, 'category').text = entry['category']
    ET.indent(rss, space='  ')
    return feed_stylesheet('<?xml version="1.0" encoding="utf-8"?>\n' + ET.tostring(rss, encoding='unicode') + '\n')


def news_item_list_node(locale: str) -> dict:
    german = locale == 'de'
    return {
        '@type': 'ItemList',
        '@id': BASE + '/#neuigkeiten',
        'name': 'Neuigkeiten aus meiner Entwicklung' if german else 'Latest news from my development',
        'itemListElement': [
            {'@type': 'ListItem', 'position': index, 'url': BASE + news_url(entry['id'], locale),
             'name': entry[locale]['title']}
            for index, entry in enumerate(sorted_news(), 1)
        ],
    }


def news_paths() -> list[str]:
    paths = [archive_url('de'), archive_url('en'), timeline_url('de'), timeline_url('en')]
    for entry in sorted_news():
        paths.extend([news_url(entry['id'], 'de'), news_url(entry['id'], 'en')])
    return paths


def sitemap_entries() -> list[dict]:
    """Return every indexable HTML page with its language alternates."""
    latest = sorted_news()[0]['date']
    entries = []

    def add(path: str, de_path: str, en_path: str, lastmod: str | None = None):
        alternates = {'de': BASE + de_path, 'en': BASE + en_path, 'x-default': BASE + de_path}
        entry = {'loc': BASE + path, 'alternates': alternates}
        if lastmod:
            entry['lastmod'] = lastmod
        entries.append(entry)

    add('/', '/', '/en/')
    add('/en/', '/', '/en/')
    add(archive_url('de'), archive_url('de'), archive_url('en'), latest)
    add(archive_url('en'), archive_url('de'), archive_url('en'), latest)
    add(timeline_url('de'), timeline_url('de'), timeline_url('en'), latest)
    add(timeline_url('en'), timeline_url('de'), timeline_url('en'), latest)
    for item in sorted_news():
        de_path = news_url(item['id'], 'de')
        en_path = news_url(item['id'], 'en')
        add(de_path, de_path, en_path, item['date'])
        add(en_path, de_path, en_path, item['date'])
    return entries


def build_outputs() -> dict:
    outputs = {}
    for locale in ('de', 'en'):
        archive = archive_url(locale)
        outputs[ROOT / archive.lstrip('/') / 'index.html'] = _archive(locale)
        timeline = timeline_url(locale)
        outputs[ROOT / timeline.lstrip('/') / 'index.html'] = _timeline(locale)
        outputs[ROOT / feed_url(locale).lstrip('/')] = _feed(locale)
        for entry in sorted_news():
            path = news_url(entry['id'], locale)
            outputs[ROOT / path.lstrip('/') / 'index.html'] = _detail(entry, locale)
    return outputs


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='Fail if generated output differs; write nothing.')
    args = parser.parse_args()
    load_all()
    outputs = build_outputs()
    changed = [path for path, content in outputs.items()
               if not path.exists() or path.read_text() != content]
    if args.check:
        if changed:
            print('Generated output differs: ' + ', '.join(str(p.relative_to(ROOT)) for p in changed))
            raise SystemExit(1)
        print(f'News pages current ({len(outputs)} files).')
        return
    for path, content in outputs.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    print(f'News pages: {len(outputs)} built from tools/content/news.json.')


if __name__ == '__main__':
    main()
