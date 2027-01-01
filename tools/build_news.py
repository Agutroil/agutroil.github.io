#!/usr/bin/env python3
"""Build the bilingual news archive and detail pages from tools/content/news.json."""
from __future__ import annotations

from html import escape
import json

from site_assets import ROOT, image_size
from site_content import archive_url, load_all, news_url, sorted_news
from site_layout import footer

BASE = 'https://agutroil.github.io'
PREVIEW = '/assets/preview.jpg'


def _clean(text: str) -> str:
    return '\n'.join(line.rstrip() for line in text.splitlines())


def _version_line(entry: dict, locale: str) -> str:
    project = escape(entry['project'])
    version = f' · Version {escape(entry["version"])}' if entry.get('version') else ''
    return f'<span>{project}</span>{version}'


def _image_meta(entry: dict, locale: str) -> tuple[str, int, int]:
    if entry.get('image'):
        src = entry['image'][locale]
        width, height = image_size(ROOT / src.lstrip('/'))
        return src, width, height
    width, height = image_size(ROOT / PREVIEW.lstrip('/'))
    return PREVIEW, width, height


def render_home_news(locale: str) -> str:
    german = locale == 'de'
    entries = sorted_news()[:3]
    heading = 'Aktuelles aus meiner Entwicklung' if german else 'Latest news from my development'
    label = 'Neuigkeiten' if german else 'News'
    archive = archive_url(locale)
    cards = []
    for entry in entries:
        content = entry[locale]
        link = news_url(entry['id'], locale)
        image = ''
        if entry.get('image'):
            src = entry['image'][locale]
            width, height = image_size(ROOT / src.lstrip('/'))
            alt = escape(entry['image']['alt'][locale], quote=True)
            image = (f'<a class="news-image" href="{link}"><img src="{escape(src)}" width="{width}" '
                     f'height="{height}" decoding="async" alt="{alt}" /></a>')
        more = 'Weiterlesen' if german else 'Read more'
        cards.append(f'''          <article class="news-card">
            <p class="news-meta"><time datetime="{escape(entry['date'])}">{escape(entry['date'])}</time> · {_version_line(entry, locale)}</p>
            <h3><a href="{link}">{escape(content['title'])}</a></h3>
            <p>{escape(content['summary'])}</p>
            {image}
            <a class="news-more" href="{link}">{more}<span class="visually-hidden">: {escape(content['title'])}</span> →</a>
          </article>''')
    archive_label = 'Alle Meldungen im Archiv' if german else 'All news in the archive'
    return _clean(f'''      <section class="wrap news-home" id="neuigkeiten" tabindex="-1">
        <p class="label">{label}</p>
        <h2>{heading}</h2>
        <div class="news-grid">
{chr(10).join(cards)}
        </div>
        <p class="news-archive"><a class="outline" href="{archive}">{archive_label} →</a></p>
      </section>''')


def _head(locale: str, title: str, description: str, path: str, counterpart: str,
          og_type: str, image: str, image_width: int, image_height: int, structured_data: dict) -> str:
    german = locale == 'de'
    canonical = BASE + path
    de_url = path if german else counterpart
    en_url = counterpart if german else path
    og_locale = 'de_DE' if german else 'en_US'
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
    <meta property="og:image:alt" content="{escape(title, quote=True)}" />
    <meta name="twitter:card" content="summary_large_image" />
    <meta name="twitter:title" content="{escape(title, quote=True)}" />
    <meta name="twitter:description" content="{escape(description, quote=True)}" />
    <meta name="twitter:image" content="{BASE + image}" />
    <script type="application/ld+json">
{json.dumps(structured_data, ensure_ascii=False, indent=2)}
    </script>
    <link rel="stylesheet" href="/assets/night.css?v=stack2" />
    <link rel="stylesheet" href="/assets/projects.css?v=responsive1" />
    <link rel="stylesheet" href="/assets/breeze.css?v=profile2" />
    <link rel="stylesheet" href="/assets/footer-links.css" />
    <link rel="stylesheet" href="/assets/news.css" />
    <script defer src="/assets/portfolio.js?v=sections1"></script>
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
          ><a href="{home}#projekte">{'Meine Projekte' if german else 'My projects'}</a
          ><a href="{home}#technologien">{'Technologien' if german else 'Tech stack'}</a
          ><a href="{home}#faq">FAQ</a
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
    foot = footer(locale)
    return _clean(head + '\n' + _header(locale, de_url, en_url) + '\n    <main id="main">\n' + main +
                   '\n    </main>\n' + foot.rstrip() + '\n  </body>\n</html>') + '\n'


def _archive(locale: str) -> str:
    german = locale == 'de'
    path = archive_url(locale)
    counterpart = archive_url('en' if german else 'de')
    title = 'Neuigkeiten · Agutroil' if german else 'News · Agutroil'
    description = ('Neuigkeiten aus der Entwicklung von Anton Deister (Agutroil): Faltora, Portfolio und offene Arbeiten.'
                   if german else
                   'News from the development of Anton Deister (Agutroil): Faltora, portfolio and open work.')
    heading = 'Neuigkeiten' if german else 'News'
    intro = ('Meldungen aus meiner Entwicklung, neueste zuerst.' if german else
             'News from my development, newest first.')
    cards = []
    for entry in sorted_news():
        content = entry[locale]
        link = news_url(entry['id'], locale)
        image = ''
        if entry.get('image'):
            src = entry['image'][locale]
            width, height = image_size(ROOT / src.lstrip('/'))
            alt = escape(entry['image']['alt'][locale], quote=True)
            image = (f'<a class="news-image" href="{link}"><img src="{escape(src)}" width="{width}" '
                     f'height="{height}" decoding="async" alt="{alt}" /></a>')
        more = 'Weiterlesen' if german else 'Read more'
        cards.append(f'''        <article class="news-card">
          <p class="news-meta"><time datetime="{escape(entry['date'])}">{escape(entry['date'])}</time> · {_version_line(entry, locale)}</p>
          <h2><a href="{link}">{escape(content['title'])}</a></h2>
          <p>{escape(content['summary'])}</p>
          {image}
          <a class="news-more" href="{link}">{more}<span class="visually-hidden">: {escape(content['title'])}</span> →</a>
        </article>''')
    back = '← Zur Startseite' if german else '← Back to home'
    home = '/' if german else '/en/'
    main = f'''      <section class="wrap news-page" id="neuigkeiten" tabindex="-1">
        <p class="label">Agutroil</p>
        <h1>{heading}</h1>
        <p class="lead">{intro}</p>
        <div class="news-grid news-archive-grid">
{chr(10).join(cards)}
        </div>
        <p class="news-back"><a class="outline" href="{home}">{back}</a></p>
      </section>'''
    structured = {
        '@context': 'https://schema.org',
        '@graph': [
            {'@type': 'CollectionPage', 'name': title, 'url': BASE + path, 'description': description,
             'inLanguage': locale,
             'isPartOf': {'@type': 'WebSite', 'name': 'Agutroil', 'url': BASE + '/'},
             'hasPart': [
                 {'@type': 'NewsArticle', 'headline': entry[locale]['title'],
                  'datePublished': entry['date'], 'url': BASE + news_url(entry['id'], locale),
                  'inLanguage': locale} for entry in sorted_news()
             ]},
            {'@type': 'BreadcrumbList', 'itemListElement': [
                {'@type': 'ListItem', 'position': 1, 'name': 'Startseite' if german else 'Home', 'item': BASE + ('/' if german else '/en/')},
                {'@type': 'ListItem', 'position': 2, 'name': heading, 'item': BASE + path},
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
    title = f'{content["title"]} · Agutroil'
    description = content['summary']
    image, width, height = _image_meta(entry, locale)
    image_markup = ''
    if entry.get('image'):
        src = entry['image'][locale]
        img_w, img_h = image_size(ROOT / src.lstrip('/'))
        alt = escape(entry['image']['alt'][locale], quote=True)
        image_markup = (f'      <figure class="news-figure"><img src="{escape(src)}" width="{img_w}" '
                        f'height="{img_h}" decoding="async" alt="{alt}" /></figure>\n')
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
            {'@type': 'NewsArticle', 'headline': content['title'], 'description': description,
             'datePublished': entry['date'], 'inLanguage': locale, 'url': BASE + path,
             'mainEntityOfPage': {'@id': BASE + path},
             'author': {'@type': 'Person', 'name': 'Anton Deister', 'alternateName': 'Agutroil'},
             'publisher': {'@type': 'Organization', 'name': 'Agutroil', 'url': BASE + '/'},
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
    paths = [archive_url('de'), archive_url('en')]
    for entry in sorted_news():
        paths.extend([news_url(entry['id'], 'de'), news_url(entry['id'], 'en')])
    return paths


def build_outputs() -> dict:
    outputs = {}
    for locale in ('de', 'en'):
        archive = archive_url(locale)
        outputs[ROOT / archive.lstrip('/') / 'index.html'] = _archive(locale)
        for entry in sorted_news():
            path = news_url(entry['id'], locale)
            outputs[ROOT / path.lstrip('/') / 'index.html'] = _detail(entry, locale)
    return outputs


def main() -> None:
    load_all()
    outputs = build_outputs()
    for path, content in outputs.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    print(f'News pages: {len(outputs)} built from tools/content/news.json.')


if __name__ == '__main__':
    main()
