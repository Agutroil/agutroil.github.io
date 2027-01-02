#!/usr/bin/env python3
"""Build the portfolio and shared footer; never reads another repository."""
import argparse
import difflib
import json
import re
from string import Template

from site_assets import ROOT
from site_styles import HOME_CSS, inline_css
from build_home import render_home_hero, render_home_projects
from site_content import feature_list, load_versions, portfolio_version, seo_for
from site_layout import database_book, footer, screenshot_dialog
from site_structured import (faltora_properties, organization as organization_node,
                             person as person_node, website as website_node)

FOOTER_PATTERN = r'[ \t]*<!-- Shared footer:.*?[ \t]*<!-- End shared footer -->\n?'
EN_NEWS_PATTERN = r'[ \t]*<!-- news-home:start -->.*?[ \t]*<!-- news-home:end -->'
HERO_PATTERN = r'[ \t]*<!-- home-hero:start -->.*?[ \t]*<!-- home-hero:end -->'
PROJECTS_PATTERN = r'[ \t]*<!-- home-projects:start -->.*?[ \t]*<!-- home-projects:end -->'
INLINE_CSS_PATTERN = r'[ \t]*<!-- inline-css:start -->.*?[ \t]*<!-- inline-css:end -->'
LEGAL_PAGES = {
    'impressum.html': ('de', '/impressum.html', '/legal-notice.html'),
    'datenschutz.html': ('de', '/datenschutz.html', '/privacy.html'),
    'legal-notice.html': ('en', '/impressum.html', '/legal-notice.html'),
    'privacy.html': ('en', '/datenschutz.html', '/privacy.html'),
}


def build_outputs():
    templates = ROOT / 'tools/templates'
    header = (templates / 'portfolio-header.html').read_text().rstrip()
    person = {'@type': 'Person', '@id': 'https://agutroil.github.io/#person',
              'name': 'Anton Deister', 'alternateName': 'Agutroil', 'url': 'https://agutroil.github.io/',
              'image': 'https://agutroil.github.io/assets/anton-deister-profile.webp',
              'sameAs': ['https://github.com/Agutroil'],
              'knowsAbout': ['C++', 'Python', 'PHP', 'JavaScript', 'GDScript', 'HTML5', 'CSS3',
                             'WordPress', 'Godot Engine', 'Debian GNU/Linux', 'Linux', 'Windows',
                             'Git', 'GitHub', 'GitHub Actions', 'Node.js', 'Web Development',
                             'Game Development', 'Software Development']}
    schema = {'@context': 'https://schema.org', '@graph': [person,
              {'@type': 'WebSite', '@id': 'https://agutroil.github.io/#website',
               'name': 'Agutroil', 'url': 'https://agutroil.github.io/',
               'inLanguage': 'de', 'author': {'@id': person['@id']}},
              {'@type': 'ProfilePage', 'url': 'https://agutroil.github.io/',
               'name': 'Anton Deister | Agutroil – Entwickler, Linux, Games & Web',
               'mainEntity': {'@id': person['@id']},
               'isPartOf': {'@id': 'https://agutroil.github.io/#website'}}]}
    from build_news import build_outputs as build_news, news_item_list_node, render_home_news
    current_version = load_versions()['startingPoint']
    missing = {'@type': 'WebPage', '@id': 'https://agutroil.github.io/404.html',
               'name': seo_for('/404.html')['title'], 'url': 'https://agutroil.github.io/404.html',
               'inLanguage': 'de', 'isPartOf': website_node('de')}
    missing_crumbs = {'@type': 'BreadcrumbList', 'itemListElement': [
        {'@type': 'ListItem', 'position': 1, 'name': 'Startseite', 'item': 'https://agutroil.github.io/'},
        {'@type': 'ListItem', 'position': 2, 'name': '404', 'item': 'https://agutroil.github.io/404.html'}]}
    missing_graph = {'@context': 'https://schema.org', '@graph': [organization_node(), person_node(), missing, missing_crumbs]}
    german_home = Template((templates / 'portfolio-home.html').read_text()).substitute(
        header=header.replace('<a href="/">Startseite</a>', '<a href="/" aria-current="page">Startseite</a>', 1),
        footer=footer('de'), database_book=database_book(), lightbox=screenshot_dialog('de'),
        inline_css=inline_css(*HOME_CSS),
        software_version=current_version,
        portfolio_version=portfolio_version(),
        feature_list_json=json.dumps(feature_list('de'), ensure_ascii=False),
        faltora_properties_json=json.dumps(faltora_properties('de'), ensure_ascii=False, indent=2),
        news_list_json=json.dumps(news_item_list_node('de'), ensure_ascii=False, indent=2),
        news_home=render_home_news('de'),
        structured_data=json.dumps(schema, ensure_ascii=False, indent=2))
    if not re.search(HERO_PATTERN, german_home, re.S) or not re.search(PROJECTS_PATTERN, german_home, re.S):
        raise ValueError('Homepage markers missing from tools/templates/portfolio-home.html')
    german_home = re.sub(HERO_PATTERN, lambda _: '        <!-- home-hero:start -->\n' + render_home_hero('de') + '\n        <!-- home-hero:end -->', german_home, count=1, flags=re.S)
    german_home = re.sub(PROJECTS_PATTERN, lambda _: '      <!-- home-projects:start -->\n' + render_home_projects('de') + '\n      <!-- home-projects:end -->', german_home, count=1, flags=re.S)
    gone = {'@type': 'WebPage', '@id': 'https://agutroil.github.io/410.html',
            'name': '410 Gone – Adresse dauerhaft entfernt',
            'url': 'https://agutroil.github.io/410.html',
            'inLanguage': 'de', 'isPartOf': website_node('de')}
    gone_crumbs = {'@type': 'BreadcrumbList', 'itemListElement': [
        {'@type': 'ListItem', 'position': 1, 'name': 'Startseite', 'item': 'https://agutroil.github.io/'},
        {'@type': 'ListItem', 'position': 2, 'name': '410 Gone', 'item': 'https://agutroil.github.io/410.html'}]}
    gone_graph = {'@context': 'https://schema.org', '@graph': [organization_node(), person_node(), gone, gone_crumbs]}
    outputs = {ROOT / 'index.html': german_home,
        ROOT / '404.html': Template((templates / '404.html').read_text()).substitute(
            header=header, footer=footer('de'),
            structured_data=json.dumps(missing_graph, ensure_ascii=False, indent=2)),
        ROOT / '410.html': Template((templates / '410.html').read_text()).substitute(
            header=header, footer=footer('de'),
            structured_data=json.dumps(gone_graph, ensure_ascii=False, indent=2))}
    # Only synchronize this marked fragment; the hand-authored game page stays editable.
    game = ROOT / 'Nythara/index.html'
    text = game.read_text()
    if not re.search(FOOTER_PATTERN, text, re.S):
        raise ValueError('Shared footer markers missing from Nythara/index.html')
    outputs[game] = re.sub(FOOTER_PATTERN, lambda _: footer('de'), text, count=1, flags=re.S)
    # The English homepage is hand-authored. Keep the marked news section in sync.
    english = ROOT / 'en/index.html'
    english_text = english.read_text()
    if not re.search(EN_NEWS_PATTERN, english_text, re.S):
        raise ValueError('News markers missing from en/index.html')
    english_text = re.sub(EN_NEWS_PATTERN, lambda _: '      <!-- news-home:start -->\n' + render_home_news('en')
                          + '\n      <!-- news-home:end -->', english_text, count=1, flags=re.S)
    if not re.search(FOOTER_PATTERN, english_text, re.S):
        raise ValueError('Shared footer markers missing from en/index.html')
    if not re.search(INLINE_CSS_PATTERN, english_text, re.S):
        raise ValueError('Inline CSS markers missing from en/index.html')
    english_text = re.sub(INLINE_CSS_PATTERN, lambda _: '    <!-- inline-css:start -->\n    ' + inline_css(*HOME_CSS)
                          + '\n    <!-- inline-css:end -->', english_text, count=1, flags=re.S)
    if not re.search(HERO_PATTERN, english_text, re.S) or not re.search(PROJECTS_PATTERN, english_text, re.S):
        raise ValueError('Homepage markers missing from en/index.html')
    english_text = re.sub(HERO_PATTERN, lambda _: '        <!-- home-hero:start -->\n' + render_home_hero('en') + '\n        <!-- home-hero:end -->', english_text, count=1, flags=re.S)
    english_text = re.sub(PROJECTS_PATTERN, lambda _: '      <!-- home-projects:start -->\n' + render_home_projects('en') + '\n      <!-- home-projects:end -->', english_text, count=1, flags=re.S)
    english_text = re.sub(r'(<span>Faltora Studio )\d+\.\d+\.\d+(<small>)', lambda m: m.group(1) + current_version + m.group(2), english_text, count=1)
    english_text = re.sub(r'("softwareVersion":\s*")[^"]+(")', lambda m: m.group(1) + current_version + m.group(2), english_text, count=1)
    english_text = re.sub(r'("version":\s*")[^"]+(")', lambda m: m.group(1) + portfolio_version() + m.group(2), english_text, count=1)
    outputs[english] = re.sub(FOOTER_PATTERN, lambda _: footer('en'), english_text, count=1, flags=re.S)
    # Legal pages keep their text byte-for-byte; only the marked footer is shared.
    for name, (language, de_url, en_url) in LEGAL_PAGES.items():
        path = ROOT / name
        legal_text = path.read_text()
        if not re.search(FOOTER_PATTERN, legal_text, re.S):
            raise ValueError(f'Shared footer markers missing from {name}')
        rendered = footer(language).rstrip() + '\n'
        # Mark the current legal page in its own footer link.
        rendered = rendered.replace(f'<a href="/{name}">', f'<a href="/{name}" aria-current="page">', 1)
        outputs[path] = re.sub(FOOTER_PATTERN, lambda _: rendered, legal_text, count=1, flags=re.S)
    from build_changelog import build_outputs as build_changelog
    from build_projects import build_outputs as build_projects
    outputs.update(build_news())
    outputs.update(build_changelog())
    outputs.update(build_projects())
    from build_feed_pages import build_outputs as build_feed_pages
    outputs.update(build_feed_pages())
    from build_search import build_outputs as build_search
    outputs.update(build_search(outputs))
    return outputs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    outputs = build_outputs()
    changed = [p for p, content in outputs.items() if not p.exists() or p.read_text() != content]
    if args.check and changed:
        for path in changed:
            current = path.read_text().splitlines() if path.exists() else []
            expected = outputs[path].splitlines()
            print(f'Generated output differs: {path.relative_to(ROOT)}')
            for line in difflib.unified_diff(current, expected, fromfile='current', tofile='expected', lineterm=''):
                print(line)
        raise SystemExit('Regenerate shared layout: ' + ', '.join(str(p.relative_to(ROOT)) for p in changed))
    if not args.check:
        for path in changed:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(outputs[path])
    # Generate from the approved public JSON only, including the complete sitemap.
    from build_nythara_pages import main as build_codex
    build_codex()
    print('Portfolio, shared layout and news: current.')


if __name__ == '__main__':
    main()
