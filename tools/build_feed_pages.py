#!/usr/bin/env python3
"""Build static HTML preview pages for every RSS feed (German and English).

The preview pages are plain HTML with no JavaScript and no XSLT. Their entries
come from the same RSS XML that feed readers receive, so both views always show
the same titles, dates, texts and links. The original .xml addresses stay
unchanged and remain the auto-discovery targets.
"""
from __future__ import annotations

import argparse
from email.utils import parsedate_to_datetime
from html import escape
import xml.etree.ElementTree as ET
from urllib.parse import urlsplit

import build_changelog
import build_news
import build_projects
from site_assets import ROOT
from site_content import archive_url, changelog_feed_preview_url, changelog_feed_url, changelog_url
from site_layout import footer

BASE = 'https://agutroil.github.io'
STYLE = '''
.feed-preview .feed-entries { display: grid; gap: 18px; margin-top: 18px; }
.feed-preview .feed-entry { padding: 18px; border: 1px solid #6f859b; border-radius: 22px; background: #fff; box-shadow: var(--shadow); color: #29415e; overflow-wrap: anywhere; }
.feed-preview .feed-entry h3 { margin: 0.2em 0 0.45em; }
.feed-preview .feed-entry h3 a { color: #132d50; }
.feed-preview .feed-entry h3 a:hover { color: #62449e; }
.feed-preview .feed-entry p { margin: 0.35em 0; color: #29415e; }
.feed-preview .feed-entry .news-meta { color: #155578; }
.feed-preview .feed-address { margin: 26px 0 0; padding: 18px; border: 1px solid #6f859b; border-radius: 18px; background: #fff; box-shadow: var(--shadow); color: #29415e; }
.feed-preview .feed-address h2 { color: #132d50; }
.feed-preview .feed-address pre { margin: 12px 0 0; padding: 12px; border-radius: 10px; background: #eef4fa; overflow: hidden; }
.feed-preview .feed-address code { display: block; color: #132d50; font: 1rem/1.5 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; white-space: pre-wrap; overflow-wrap: anywhere; word-break: break-word; }
.sky a:focus-visible, .sky .skip:focus { outline: 3px solid #62449e; outline-offset: 3px; }
'''
CSS_BASE = (
    '    <link rel="stylesheet" href="/assets/base.min.css?v=394a6909d3" />\n'
    '    <link rel="stylesheet" href="/assets/breeze.min.css?v=fbdcd6f02066" />\n'
    '    <link rel="stylesheet" href="/assets/footer-links.min.css?v=9d987a062b" />\n'
    '    <link rel="stylesheet" href="/assets/news.min.css?v=f7f8a3b4a1" />\n'
)
CSS_EXTRA = {
    'projects': '    <link rel="stylesheet" href="/assets/projects-catalog.min.css?v=01c011f5513b" />\n',
    'changelog': '    <link rel="stylesheet" href="/assets/changelog.min.css?v=9246ebf4a7" />\n',
    'news': '',
}


def _sections() -> list[dict]:
    return [
        {
            'key': 'projects',
            'locales': {
                'de': {
                    'preview': '/projekte/feed/', 'counterpart': '/en/projects/feed/',
                    'xml': '/projekte/feed.xml', 'section': '/projekte/',
                    'section_label': 'Projektübersicht', 'link_label': 'Zur Projektübersicht',
                },
                'en': {
                    'preview': '/en/projects/feed/', 'counterpart': '/projekte/feed/',
                    'xml': '/en/projects/feed.xml', 'section': '/en/projects/',
                    'section_label': 'Projects overview', 'link_label': 'To projects overview',
                },
            },
            'feed': build_projects._feed,
            'header': lambda locale, de_url, en_url: build_projects._header(locale, de_url, en_url),
        },
        {
            'key': 'news',
            'locales': {
                'de': {
                    'preview': '/neuigkeiten/feed/', 'counterpart': '/en/news/feed/',
                    'xml': '/neuigkeiten/feed.xml', 'section': '/neuigkeiten/',
                    'section_label': 'Neuigkeiten', 'link_label': 'Zum Neuigkeiten-Archiv',
                },
                'en': {
                    'preview': '/en/news/feed/', 'counterpart': '/neuigkeiten/feed/',
                    'xml': '/en/news/feed.xml', 'section': '/en/news/',
                    'section_label': 'News', 'link_label': 'To news archive',
                },
            },
            'feed': build_news._feed,
            'header': lambda locale, de_url, en_url: build_news._header(locale, de_url, en_url),
        },
        {
            'key': 'changelog',
            'locales': {
                'de': {
                    'preview': '/changelog/feed/', 'counterpart': '/en/changelog/feed/',
                    'xml': '/changelog/changelog.xml', 'section': '/changelog/',
                    'section_label': 'Changelog', 'link_label': 'Zum Changelog',
                },
                'en': {
                    'preview': '/en/changelog/feed/', 'counterpart': '/changelog/feed/',
                    'xml': '/en/changelog/changelog.xml', 'section': '/en/changelog/',
                    'section_label': 'Changelog', 'link_label': 'To changelog',
                },
            },
            'feed': build_changelog._feed,
            'header': lambda locale, de_url, en_url: build_changelog._header(
                locale, de_url, en_url, changelog_url(locale)),
        },
    ]


def _entry(item: ET.Element, locale: str) -> str:
    german = locale == 'de'
    title = item.findtext('title') or ''
    description = item.findtext('description') or ''
    link = item.findtext('link') or ''
    parts = urlsplit(link)
    target = parts.path
    if parts.query:
        target += '?' + parts.query
    if parts.fragment:
        target += '#' + parts.fragment
    try:
        published = parsedate_to_datetime(item.findtext('pubDate') or '').date().isoformat()
    except (TypeError, ValueError):
        published = ''
    title_markup = f'<a href="{escape(target, quote=True)}">{escape(title)}</a>' if target else escape(title)
    more = 'Zur Seite' if german else 'Open page'
    return f'''        <article class="feed-entry">
          <p class="news-meta"><time datetime="{escape(published, quote=True)}">{escape(published)}</time></p>
          <h3>{title_markup}</h3>
          <p>{escape(description)}</p>
          <p><a class="news-more" href="{escape(target, quote=True)}">{more}<span class="visually-hidden">: {escape(title)}</span> →</a></p>
        </article>'''


def _page(section: dict, locale: str) -> str:
    german = locale == 'de'
    config = section['locales'][locale]
    root = ET.fromstring(section['feed'](locale))
    channel = root.find('channel')
    if channel is None:
        raise ValueError(f'Feed has no channel: {config["xml"]}')
    feed_title = channel.findtext('title') or ''
    description = channel.findtext('description') or ''
    items = channel.findall('item')
    entries = '\n'.join(_entry(item, locale) for item in items)
    path = config['preview']
    canonical = BASE + path
    de_url = path if german else config['counterpart']
    en_url = config['counterpart'] if german else path
    xml_url = BASE + config['xml']
    title = f'{feed_title} – {"Feed-Vorschau" if german else "Feed preview"}'
    header = section['header'](locale, de_url, en_url)
    foot = footer(locale).rstrip()
    label = 'Agutroil · Feed-Vorschau' if german else 'Agutroil · Feed preview'
    entries_heading = 'Einträge' if german else 'Entries'
    address_heading = 'Feed-Adresse' if german else 'Feed address'
    address_hint = (
        'Kopiere diese Adresse in deinen RSS-Reader, um neue Einträge zu erhalten.'
        if german else
        'Copy this address into your RSS reader to receive new entries.')
    nav_label = 'Bereichsnavigation' if german else 'Section navigation'
    head = f'''<!doctype html>
<html lang="{locale}">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>{escape(title)}</title>
    <meta name="description" content="{escape(description, quote=True)}" />
    <meta name="author" content="Anton Deister" />
    <meta name="theme-color" content="#c9edff" />
    <meta name="robots" content="noindex, follow" />
    <link rel="canonical" href="{canonical}" />
    <link rel="alternate" hreflang="de" href="{BASE + de_url}" />
    <link rel="alternate" hreflang="en" href="{BASE + en_url}" />
    <link rel="alternate" hreflang="x-default" href="{BASE + de_url}" />
    <link rel="alternate" type="application/rss+xml" title="{escape(feed_title, quote=True)}" href="{escape(xml_url, quote=True)}" />
    <link rel="icon" type="image/png" sizes="32x32" href="/assets/gold-star-32.png" />
    <link rel="apple-touch-icon" sizes="180x180" href="/assets/gold-star-180.png" />
{CSS_BASE}{CSS_EXTRA[section['key']]}    <style>{STYLE}    </style>
  </head>'''
    main = f'''    <main id="main" tabindex="-1">
      <section class="wrap news-page feed-preview">
        <p class="label">{label}</p>
        <h1>{escape(feed_title)}</h1>
        <p class="lead">{escape(description)}</p>
        <nav class="news-nav" aria-label="{nav_label}">
          <a class="outline" href="{config['section']}">{config['link_label']}</a>
        </nav>
        <section class="feed-entries" aria-labelledby="feed-entries-title">
          <h2 id="feed-entries-title">{entries_heading}</h2>
{entries}
        </section>
        <section class="feed-address" aria-labelledby="feed-address-title">
          <h2 id="feed-address-title">{address_heading}</h2>
          <p>{address_hint}</p>
          <pre><code>{escape(xml_url)}</code></pre>
        </section>
      </section>
    </main>'''
    return '\n'.join(line.rstrip() for line in
                     (head + '\n' + header + '\n' + main + '\n' + foot + '\n  </body>\n</html>').splitlines()) + '\n'


def build_outputs() -> dict:
    outputs = {}
    for section in _sections():
        for locale in ('de', 'en'):
            path = section['locales'][locale]['preview']
            outputs[ROOT / path.lstrip('/') / 'index.html'] = _page(section, locale)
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
        print(f'Feed preview pages current ({len(outputs)} files).')
        return
    for path, content in outputs.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    print(f'Feed preview pages: {len(outputs)} built from the RSS feeds.')


if __name__ == '__main__':
    main()
