#!/usr/bin/env python3
"""Build the bilingual project overview, project detail pages and RSS feeds."""
from __future__ import annotations

import argparse

from datetime import date, datetime, time, timezone
from email.utils import format_datetime
from html import escape
import json
import xml.etree.ElementTree as ET

from site_assets import ROOT, avif_srcset, image_preload, image_size, responsive_srcset
from site_content import (archive_url, changelog_anchor, changelog_current_url, changelog_url, load_projects,
                          portfolio_version, seo_for)
from site_layout import footer
from site_structured import faltora_application, organization, person, website
from site_styles import inline_css

BASE = 'https://agutroil.github.io'
PREVIEW = '/assets/anton-deister-social-1200x630.webp'
ATOM = 'http://www.w3.org/2005/Atom'
ET.register_namespace('atom', ATOM)
STATUS_LABELS = {
    'active': {'de': 'Aktiv', 'en': 'Active'},
    'paused': {'de': 'Pausiert', 'en': 'Paused'},
    'in-progress': {'de': 'In Arbeit', 'en': 'In progress'},
}


def _clean(text: str) -> str:
    return '\n'.join(line.rstrip() for line in text.splitlines())


def _rfc822(value: str) -> str:
    return format_datetime(datetime.combine(date.fromisoformat(value), time(0), tzinfo=timezone.utc), usegmt=True)


def projects_index_url(locale: str) -> str:
    return '/projekte/' if locale == 'de' else '/en/projects/'


def projects_feed_url(locale: str) -> str:
    return projects_index_url(locale) + 'feed.xml'


def projects_feed_preview_url(locale: str) -> str:
    return projects_index_url(locale) + 'feed/'


def project_url(slug: str, locale: str) -> str:
    return projects_index_url(locale) + slug + '/'


def projects_paths() -> list[str]:
    paths = []
    for locale in ('de', 'en'):
        paths.append(projects_index_url(locale))
        for project in load_projects()['projects']:
            paths.append(project_url(project['slug'], locale))
    return paths


def _sorted_projects(projects: list[dict]) -> list[dict]:
    return sorted(projects, key=lambda item: (item['lastModified'], item['name']), reverse=True)


def _status_label(project: dict, locale: str) -> str:
    return STATUS_LABELS[project['status']][locale]


def _project_node(project: dict, locale: str, path: str, description: str) -> dict:
    if project['slug'] == 'faltora':
        app = faltora_application(
            locale, description, version=project['version'], page_url=BASE + path,
            node_id=BASE + path + '#project', date_modified=project['lastModified'],
            operating_system='PHP-Webhosting' if locale == 'de' else 'PHP web hosting')
        return app
    return {
        '@type': 'CreativeWork',
        '@id': BASE + path + '#project',
        'name': project['name'],
        'description': description,
        'url': BASE + path,
        'version': project['version'],
        'dateModified': project['lastModified'],
        'inLanguage': locale,
        'creator': {'@id': BASE + '/#person'},
        'publisher': {'@id': BASE + '/#organization'},
        'isPartOf': {'@type': 'WebSite', '@id': BASE + '/#website', 'name': 'Agutroil',
                     'url': BASE + '/', 'version': portfolio_version(),
                     'author': {'@id': BASE + '/#person'}, 'publisher': {'@id': BASE + '/#organization'}},
    }


def _head(locale: str, title: str, description: str, path: str, counterpart: str,
          og_type: str, image: str, image_width: int, image_height: int,
          structured_data: dict, feed_title: str, *, catalog_js: bool = False,
          gallery: bool = False, preload: str = '') -> str:
    german = locale == 'de'
    canonical = BASE + path
    de_url = path if german else counterpart
    en_url = counterpart if german else path
    og_locale = 'de_DE' if german else 'en_US'
    css = inline_css('base.min.css', *(['projects.min.css'] if gallery else []),
                     'breeze.min.css', 'footer-links.min.css', 'news.min.css',
                     'projects-catalog.min.css')
    preload_tag = f'    {preload}\n' if preload else ''
    scripts = ('    <script defer fetchpriority="low" src="/assets/portfolio.js?v=1f51475201"></script>\n'
               + ('    <script defer fetchpriority="low" src="/assets/studio-gallery.js?v=c383e143cbf5"></script>\n' if gallery else '')
               + ('    <script defer fetchpriority="low" src="/assets/projects-catalog.js?v=6f2b0315024b"></script>\n' if catalog_js else ''))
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
    <link rel="alternate" type="application/rss+xml" title="{escape(feed_title, quote=True)}" href="{BASE + projects_feed_url(locale)}" />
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
{preload_tag}    {css}
{scripts}  </head>'''


def _header(locale: str, de_url: str, en_url: str) -> str:
    german = locale == 'de'
    home = '/' if german else '/en/'
    label = 'Hauptnavigation' if german else 'Main navigation'
    lang_label = 'Sprache' if german else 'Language'
    skip = 'Zum Inhalt' if german else 'Skip to content'
    de_current = ' aria-current="page"' if german else ''
    en_current = '' if german else ' aria-current="page"'
    projects = projects_index_url(locale)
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
          ><a href="{projects}" aria-current="page">{'Projekte' if german else 'Projects'}</a
          ><a href="{home}#technologien">{'Technologien' if german else 'Tech stack'}</a
          ><a href="{home}#faq">FAQ</a
          ><a href="{changelog_current_url(locale)}">Changelog</a
          ><a class="outline" href="https://github.com/Agutroil">GitHub ↗︎</a>
        </nav>
      </div>
    </header>'''


def _shell(locale: str, title: str, description: str, path: str, counterpart: str,
           og_type: str, image: str, image_width: int, image_height: int,
           structured_data: dict, main: str, *, catalog_js: bool = False,
           gallery: bool = False, preload: str = '') -> str:
    german = locale == 'de'
    de_url = path if german else counterpart
    en_url = counterpart if german else path
    feed_title = 'Agutroil – Projekte' if german else 'Agutroil – Projects'
    head = _head(locale, title, description, path, counterpart, og_type, image, image_width,
                 image_height, structured_data, feed_title, catalog_js=catalog_js,
                 gallery=gallery, preload=preload)
    foot = footer(locale)
    return _clean(head + '\n' + _header(locale, de_url, en_url) + '\n    <main id="main" tabindex="-1">\n' + main +
                  '\n    </main>\n' + foot.rstrip() + '\n  </body>\n</html>') + '\n'


def _overview(locale: str) -> str:
    german = locale == 'de'
    projects = _sorted_projects(load_projects()['projects'])
    path = projects_index_url(locale)
    counterpart = projects_index_url('en' if german else 'de')
    metadata = seo_for(path)
    title = metadata['title']
    description = metadata['description']
    heading = 'Projekte' if german else 'Projects'
    intro = (
        'Öffentlich belegte Projekte von Anton Deister (Agutroil). Filtere nach Status, sortiere nach letzter Änderung oder suche nach einem Projekt.'
        if german else
        'Publicly documented projects by Anton Deister (Agutroil). Filter by status, sort by last change or search for a project.')
    search_label = 'Suche' if german else 'Search'
    search_placeholder = 'Projekte durchsuchen …' if german else 'Search projects …'
    status_label = 'Status' if german else 'Status'
    sort_label = 'Sortierung' if german else 'Sort'
    all_status = 'Alle Status' if german else 'All statuses'
    sort_options = (
        [('modified-desc', 'Zuletzt geändert'), ('modified-asc', 'Älteste Änderung zuerst'), ('name-asc', 'Name A–Z')]
        if german else
        [('modified-desc', 'Last changed'), ('modified-asc', 'Oldest change first'), ('name-asc', 'Name A–Z')])
    status_options = ''.join(
        f'<option value="{key}">{escape(STATUS_LABELS[key][locale])}</option>' for key in STATUS_LABELS)
    sort_options_html = ''.join(
        f'<option value="{value}">{escape(label)}</option>' for value, label in sort_options)
    reset_label = 'Zurücksetzen' if german else 'Reset'
    count_text = f'{len(projects)} Projekte' if german else f'{len(projects)} projects'
    empty_text = ('Keine Projekte passen zu den gewählten Filtern. Setze die Filter zurück oder ändere die Suche.'
                  if german else
                  'No projects match the selected filters. Reset the filters or change the search.')
    feed_label = 'RSS-Feed' if german else 'RSS feed'
    news_label = 'Neuigkeiten' if german else 'News'

    cards = []
    for index, project in enumerate(projects, 1):
        src = project['image'][locale]
        width, height = image_size(ROOT / src.lstrip('/'))
        alt = escape(project['imageAlt'][locale], quote=True)
        image_srcset = escape(responsive_srcset(src, (640, 960, 1280)), quote=True)
        avif = avif_srcset(src, (640, 960, 1280))
        sizes = '(max-width: 640px) calc(100vw - 84px), (max-width: 900px) 44vw, 420px'
        source = (f'<source type="image/avif" srcset="{escape(avif, quote=True)}" sizes="{sizes}" />'
                  if avif else '')
        loading = 'loading="eager" fetchpriority="high"' if index == 1 else 'loading="lazy"'
        link = project_url(project['slug'], locale)
        name = escape(project['name'])
        status = escape(_status_label(project, locale))
        show_version = project['slug'] != 'agutroil'
        search_parts = [project['name'], project['summary'][locale], project['what'][locale],
                        _status_label(project, locale), *project['capabilities'][locale]]
        if show_version:
            search_parts.append(project['version'])
        search_text = ' '.join(search_parts).lower()
        version_meta = f' · <span>Version {escape(project["version"])}</span>' if show_version else ''
        cards.append(f'''        <article class="news-card project-card" data-status="{escape(project['status'], quote=True)}" data-modified="{escape(project['lastModified'], quote=True)}" data-name="{escape(project['name'], quote=True)}" data-search="{escape(search_text, quote=True)}">
          <a class="news-image project-card-image" href="{link}"><picture>{source}<img src="{escape(src)}" srcset="{image_srcset}" sizes="{sizes}" width="{width}" height="{height}" style="aspect-ratio: {width} / {height}" {loading} decoding="async" alt="{alt}" /></picture></a>
          <p class="news-meta"><span class="news-category project-status status-{escape(project['status'])}">{status}</span>{version_meta} · <time datetime="{escape(project['lastModified'])}">{escape(project['lastModified'])}</time></p>
          <h2><a href="{link}">{name}</a></h2>
          <p>{escape(project['summary'][locale])}</p>
          <a class="news-more" href="{link}">{'Projekt ansehen' if german else 'View project'}<span class="visually-hidden">: {name}</span> →</a>
        </article>''')

    main = f'''      <section class="wrap news-page projects-page" id="projects" tabindex="-1">
        <p class="label">Agutroil · {'Projekte' if german else 'Projects'}</p>
        <h1>{heading}</h1>
        <p class="lead">{escape(intro)}</p>
        <form class="news-filters projects-filters" id="projects-filters" method="get" action="{path}" aria-label="{'Projekte filtern' if german else 'Filter projects'}">
          <div class="news-filter-field">
            <label for="projects-search">{search_label}</label>
            <input type="search" id="projects-search" name="q" autocomplete="off" aria-controls="projects-list" aria-describedby="projects-count projects-empty" placeholder="{escape(search_placeholder, quote=True)}" />
          </div>
          <div class="news-filter-field">
            <label for="projects-status">{status_label}</label>
            <select id="projects-status" name="status" aria-describedby="projects-count projects-empty">
              <option value="">{all_status}</option>
              {status_options}
            </select>
          </div>
          <div class="news-filter-field">
            <label for="projects-sort">{sort_label}</label>
            <select id="projects-sort" name="sort" aria-describedby="projects-count projects-empty">
              {sort_options_html}
            </select>
          </div>
          <button id="projects-reset" class="outline" type="button">{reset_label}</button>
          <output id="projects-count" role="status" aria-live="polite" aria-atomic="true" for="projects-search projects-status projects-sort">{count_text}</output>
        </form>
        <p id="projects-empty" class="projects-empty" role="status" aria-live="polite" hidden="">{escape(empty_text)}</p>
        <div id="projects-list" class="news-grid projects-grid">
{chr(10).join(cards)}
        </div>
        <nav class="news-nav" aria-label="{'Projektverweise' if german else 'Project links'}">
          <a class="outline" href="{projects_feed_preview_url(locale)}">{feed_label}</a>
          <a class="outline" href="{archive_url(locale)}">{news_label}</a>
          <a class="outline" href="{changelog_current_url(locale)}">Changelog</a>
        </nav>
      </section>'''

    first = projects[0]
    image, width, height = first['image'][locale], *image_size(ROOT / first['image'][locale].lstrip('/'))
    overview_preload = image_preload(image, (640, 960, 1280),
                                     '(max-width: 640px) calc(100vw - 84px), (max-width: 900px) 44vw, 420px')
    structured = {
        '@context': 'https://schema.org',
        '@graph': [
            organization(), person(), website(locale),
            {
                '@type': 'CollectionPage',
                '@id': BASE + path + '#collection',
                'name': title,
                'url': BASE + path,
                'description': description,
                'inLanguage': locale,
                'isPartOf': {'@type': 'WebSite', 'name': 'Agutroil', 'url': BASE + '/',
                             'version': portfolio_version()},
                'mainEntity': {
                    '@type': 'ItemList',
                    'numberOfItems': len(projects),
                    'itemListElement': [
                        {
                            '@type': 'ListItem',
                            'position': index,
                            'name': project['name'],
                            'url': BASE + project_url(project['slug'], locale),
                            'description': project['summary'][locale],
                            'image': BASE + project['image'][locale],
                        }
                        for index, project in enumerate(projects, 1)
                    ],
                },
            },
            {
                '@type': 'BreadcrumbList',
                'itemListElement': [
                    {'@type': 'ListItem', 'position': 1, 'name': 'Startseite' if german else 'Home',
                     'item': BASE + ('/' if german else '/en/')},
                    {'@type': 'ListItem', 'position': 2, 'name': heading, 'item': BASE + path},
                ],
            },
        ],
    }
    return _shell(locale, title, description, path, counterpart, 'website', image, width, height,
                  structured, main, catalog_js=True, preload=overview_preload)


def _detail(project: dict, locale: str) -> str:
    german = locale == 'de'
    path = project_url(project['slug'], locale)
    counterpart = project_url(project['slug'], 'en' if german else 'de')
    metadata = seo_for(path)
    title = metadata['title']
    description = metadata['description']
    image = project['image'][locale]
    width, height = image_size(ROOT / image.lstrip('/'))
    hero_alt = escape(project['imageAlt'][locale], quote=True)
    hero_srcset = escape(responsive_srcset(image, (640, 960, 1280)), quote=True)
    hero_avif = avif_srcset(image, (640, 960, 1280))
    hero_sizes = '(max-width: 760px) calc(100vw - 64px), 900px'
    hero_source = (f'<source type="image/avif" srcset="{escape(hero_avif, quote=True)}" sizes="{hero_sizes}" />'
                   if hero_avif else '')
    status = escape(_status_label(project, locale))
    show_version = project['slug'] != 'agutroil'
    version_meta = f' · <span>Version {escape(project["version"])}</span>' if show_version else ''
    capabilities = '\n'.join(f'            <li>{escape(item)}</li>' for item in project['capabilities'][locale])
    gallery = ''
    if project['gallery'][locale]:
        shots = []
        for shot in project['gallery'][locale]:
            src = shot['src']
            img_w, img_h = image_size(ROOT / src.lstrip('/'))
            srcset = escape(responsive_srcset(src, (640, 1280)), quote=True)
            avif = avif_srcset(src, (640, 1280))
            sizes = '(max-width: 640px) calc(100vw - 60px), (max-width: 900px) 42vw, 320px'
            source = (f'<source type="image/avif" srcset="{escape(avif, quote=True)}" sizes="{sizes}" />'
                      if avif else '')
            caption = escape(shot['caption'], quote=True)
            shots.append(f'''            <figure class="project-shot">
              <a href="{escape(src)}" data-caption="{caption}" aria-label="{caption} – {'in voller Größe öffnen' if german else 'open full size'}"><picture>{source}<img src="{escape(src)}" srcset="{srcset}" sizes="{sizes}" width="{img_w}" height="{img_h}" style="aspect-ratio: {img_w} / {img_h}" loading="lazy" decoding="async" alt="{escape(shot['alt'], quote=True)}" /></picture></a>
              <figcaption>{escape(shot['caption'])}</figcaption>
            </figure>''')
        gallery = f'''        <section class="project-gallery-section" aria-labelledby="screenshots-title">
          <h2 id="screenshots-title">{'Screenshots · Faltora Studio 1.28.1' if german else 'Screenshots · Faltora Studio 1.28.1'}</h2>
          <p>{'Die Aufnahmen zeigen den Prototyp aus Faltora Studio 1.28.1 in der deutschen Fassung. Wähle ein Bild für die volle Größe.' if german else 'The captures show the prototype from Faltora Studio 1.28.1 in the English version. Select an image for full size.'}</p>
          <div class="project-gallery">
{chr(10).join(shots)}
          </div>
        </section>'''
    viewer = ''
    if project['gallery'][locale]:
        first_shot = project['gallery'][locale][0]['src']
        first_shot_small = responsive_srcset(first_shot).split(',')[0].split()[0]
        viewer = f'''    <dialog class="studio-viewer" aria-labelledby="studio-caption">
      <div class="viewer-shell">
        <div class="viewer-stage">
          <img src="{escape(first_shot_small)}" srcset="{escape(responsive_srcset(first_shot, (640, 1280)), quote=True)}" sizes="(max-width: 640px) 95vw, 90vw" alt="{escape(project['gallery'][locale][0]['alt'], quote=True)}" width="1920" height="1080" style="aspect-ratio: 1920 / 1080" loading="lazy" decoding="async" draggable="false" />
        </div>
        <div class="viewer-head">
          <div aria-live="polite"><small>{'Faltora Studio 1.28.1' if german else 'Faltora Studio 1.28.1'}</small><strong id="studio-caption"></strong></div>
          <button type="button" data-action="full">{'Vollbild' if german else 'Full screen'}</button>
          <button type="button" data-action="close" autofocus aria-label="{'Schließen' if german else 'Close'}"><span aria-hidden="true">×</span></button>
        </div>
        <div class="viewer-tools">
          <button type="button" data-action="prev" aria-label="{'Voriges Bild' if german else 'Previous image'}">←</button>
          <button type="button" data-action="out" aria-label="{'Verkleinern' if german else 'Zoom out'}">−</button>
          <button type="button" data-action="reset" aria-label="{'Zoom zurücksetzen' if german else 'Reset zoom'}">100%</button>
          <button type="button" data-action="in" aria-label="{'Vergrößern' if german else 'Zoom in'}">+</button>
          <button type="button" data-action="next" aria-label="{'Nächstes Bild' if german else 'Next image'}">→</button>
        </div>
      </div>
    </dialog>
'''
    links = '\n'.join(
        f'            <li><a href="{escape(item["href"], quote=True)}">{escape(item["label"])}</a></li>'
        for item in project['links'][locale])
    main = f'''      <article class="wrap news-page projects-page project-detail" aria-labelledby="project-title">
        <p class="label">Agutroil · {'Projekt' if german else 'Project'}</p>
        <h1 id="project-title">{escape(project['name'])}</h1>
        <p class="lead">{escape(project['summary'][locale])}</p>
        <p class="news-meta project-meta"><span class="news-category project-status status-{escape(project['status'])}">{status}</span>{version_meta} · <time datetime="{escape(project['date'])}">{escape(project['date'])}</time></p>
        <figure class="news-figure project-hero"><picture>{hero_source}<img src="{escape(image)}" srcset="{hero_srcset}" sizes="{hero_sizes}" width="{width}" height="{height}" style="aspect-ratio: {width} / {height}" loading="eager" fetchpriority="high" decoding="async" alt="{hero_alt}" /></picture></figure>
        <div class="project-detail-body">
          <section aria-labelledby="what-title">
            <h2 id="what-title">{'Was es ist' if german else 'What it is'}</h2>
            <p>{escape(project['what'][locale])}</p>
          </section>
          <section aria-labelledby="users-title">
            <h2 id="users-title">{'Wer es nutzt' if german else 'Who uses it'}</h2>
            <p>{escape(project['users'][locale])}</p>
          </section>
          <section aria-labelledby="capabilities-title">
            <h2 id="capabilities-title">{'Was es kann' if german else 'What it can do'}</h2>
            <ul class="project-capabilities">
{capabilities}
            </ul>
          </section>
          <section aria-labelledby="state-title">
            <h2 id="state-title">{'Stand und Version' if german else 'State and version'}</h2>
            <p>{escape(project['statusText'][locale])}</p>
          </section>
          <section aria-labelledby="tech-title">
            <h2 id="tech-title">{'Technik einfach erklärt' if german else 'Technology in simple terms'}</h2>
            <p>{escape(project['tech'][locale])}</p>
          </section>
        </div>
{gallery + chr(10) if gallery else ''}        {viewer if gallery else ''}        <section class="project-links-section" aria-labelledby="links-title">
          <h2 id="links-title">{'Verweise' if german else 'Links'}</h2>
          <ul class="project-links">
{links}
          </ul>
          <p class="project-source-note">{escape(project['sourceNote'][locale])}</p>
        </section>
        <p class="news-back"><a class="outline" href="{projects_index_url(locale)}">{'← Alle Projekte' if german else '← All projects'}</a></p>
      </article>'''

    structured = {
        '@context': 'https://schema.org',
        '@graph': [
            organization(), person(), website(locale),
            _project_node(project, locale, path, description),
            {
                '@type': 'BreadcrumbList',
                'itemListElement': [
                    {'@type': 'ListItem', 'position': 1, 'name': 'Startseite' if german else 'Home',
                     'item': BASE + ('/' if german else '/en/')},
                    {'@type': 'ListItem', 'position': 2, 'name': 'Projekte' if german else 'Projects',
                     'item': BASE + projects_index_url(locale)},
                    {'@type': 'ListItem', 'position': 3, 'name': project['name'], 'item': BASE + path},
                ],
            },
        ],
    }
    return _shell(locale, title, description, path, counterpart, 'article', image, width, height,
                  structured, main, gallery=bool(project['gallery'][locale]),
                  preload=image_preload(image, (640, 960, 1280), hero_sizes))


def _feed(locale: str) -> str:
    german = locale == 'de'
    projects = _sorted_projects(load_projects()['projects'])
    rss = ET.Element('rss', {'version': '2.0'})
    channel = ET.SubElement(rss, 'channel')
    ET.SubElement(channel, 'title').text = 'Agutroil – Projekte' if german else 'Agutroil – Projects'
    ET.SubElement(channel, 'link').text = BASE + projects_index_url(locale)
    ET.SubElement(channel, 'description').text = (
        'Öffentlich belegte Projekte von Anton Deister (Agutroil).' if german else
        'Publicly documented projects by Anton Deister (Agutroil).')
    ET.SubElement(channel, 'language').text = 'de-DE' if german else 'en'
    ET.SubElement(channel, 'lastBuildDate').text = _rfc822(projects[0]['lastModified'])
    ET.SubElement(channel, f'{{{ATOM}}}link', {
        'href': BASE + projects_feed_url(locale), 'rel': 'self', 'type': 'application/rss+xml'})
    for project in projects:
        link = BASE + project_url(project['slug'], locale)
        item = ET.SubElement(channel, 'item')
        ET.SubElement(item, 'title').text = project['name']
        ET.SubElement(item, 'link').text = link
        guid = ET.SubElement(item, 'guid', {'isPermaLink': 'true'})
        guid.text = link
        ET.SubElement(item, 'pubDate').text = _rfc822(project['lastModified'])
        ET.SubElement(item, 'description').text = project['summary'][locale]
        ET.SubElement(item, 'category').text = _status_label(project, locale)
    overview_link = BASE + projects_index_url(locale)
    overview = ET.SubElement(channel, 'item')
    ET.SubElement(overview, 'title').text = 'Projektübersicht' if german else 'Projects overview'
    ET.SubElement(overview, 'link').text = overview_link
    guid = ET.SubElement(overview, 'guid', {'isPermaLink': 'true'})
    guid.text = overview_link
    ET.SubElement(overview, 'pubDate').text = _rfc822(projects[0]['lastModified'])
    ET.SubElement(overview, 'description').text = (
        'Alle öffentlich belegten Projekte von Anton Deister (Agutroil) mit Status, Sortierung und Suche.'
        if german else
        'All publicly documented projects by Anton Deister (Agutroil) with status, sorting and search.')
    ET.SubElement(overview, 'category').text = 'Projekte' if german else 'Projects'
    ET.indent(rss, space='  ')
    return '<?xml version="1.0" encoding="utf-8"?>\n' + ET.tostring(rss, encoding='unicode') + '\n'


def sitemap_entries() -> list[dict]:
    projects = load_projects()['projects']
    latest = max(project['lastModified'] for project in projects)
    entries = []
    for locale in ('de', 'en'):
        de_path = projects_index_url('de')
        en_path = projects_index_url('en')
        path = projects_index_url(locale)
        entries.append({
            'loc': BASE + path,
            'lastmod': latest,
            'alternates': {'de': BASE + de_path, 'en': BASE + en_path, 'x-default': BASE + de_path},
        })
    for project in projects:
        for locale in ('de', 'en'):
            de_path = project_url(project['slug'], 'de')
            en_path = project_url(project['slug'], 'en')
            path = project_url(project['slug'], locale)
            entries.append({
                'loc': BASE + path,
                'lastmod': project['lastModified'],
                'alternates': {'de': BASE + de_path, 'en': BASE + en_path, 'x-default': BASE + de_path},
            })
    return entries


def build_outputs() -> dict:
    projects = load_projects()['projects']
    outputs = {}
    for locale in ('de', 'en'):
        outputs[ROOT / projects_index_url(locale).lstrip('/') / 'index.html'] = _overview(locale)
        outputs[ROOT / projects_feed_url(locale).lstrip('/')] = _feed(locale)
        for project in projects:
            outputs[ROOT / project_url(project['slug'], locale).lstrip('/') / 'index.html'] = _detail(project, locale)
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
        print(f'Project pages current ({len(outputs)} files).')
        return
    for path, content in outputs.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    print(f'Project pages: {len(outputs)} files built from tools/content/projects.json.')


if __name__ == '__main__':
    main()
