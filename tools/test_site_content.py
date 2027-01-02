"""Tests for the central content model, versions and news build."""
import json
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import bump_portfolio_version as bump
import check_versions
import build_changelog
import build_news
import build_projects
import site_content
from build_news import archive_url, news_paths, render_home_news, sitemap_entries
from site_content import (ContentError, feed_url, load_all, news_url,
                          portfolio_version, sorted_news, timeline_url)
from build_projects import project_url, projects_feed_url, projects_index_url, projects_paths


class ContentTests(unittest.TestCase):
    def test_all_content_files_load_and_validate(self):
        content = load_all()
        self.assertEqual(set(content), {'versions', 'statistics', 'features', 'news',
                                        'changelog', 'milestones', 'roadmap', 'portfolioVersion',
                                        'portfolioHistory', 'projects', 'seo'})
        self.assertEqual(content['versions']['startingPoint'], '1.35.0')
        self.assertEqual(content['versions']['historyFrom'], '1.27.0')
        self.assertEqual(content['portfolioVersion']['version'], '1.25.0')
        self.assertEqual(content['portfolioVersion']['history'][0]['version'], '1.00.0')
        self.assertEqual(content['portfolioVersion']['history'][0]['package'], 'P-AW03')
        self.assertEqual(content['portfolioVersion']['history'][-1]['package'], 'P-AW30')
        archive = content['portfolioHistory']
        self.assertIs(archive['published'], False)
        self.assertTrue(archive['note'])
        self.assertEqual([entry['version'] for entry in archive['entries']],
                         ['1.00.0', '1.01.0', '1.02.0', '1.03.0', '1.04.0'])
        self.assertEqual(archive['entries'], content['portfolioVersion']['history'][:5])
        for entry in content['portfolioVersion']['history']:
            self.assertTrue(entry['benefit']['de'])
            self.assertTrue(entry['benefit']['en'])
        self.assertEqual(len(content['changelog']['entries']), 53)
        self.assertEqual(content['changelog']['entries'][0]['version'], '1.35.0')
        self.assertEqual(content['changelog']['entries'][-1]['version'], '0.1')
        self.assertNotIn('0.7.0', {entry['version'] for entry in content['changelog']['entries']})
        self.assertEqual({entry['type'] for entry in content['changelog']['entries']}, {'feature', 'fix'})
        for entry in content['changelog']['entries']:
            self.assertTrue(entry['source'])
            self.assertIs(entry['reviewed'], True)
        for entry in content['versions']['entries']:
            self.assertIs(entry['reviewed'], True)

    def test_changelog_versions_are_unique_ordered_and_language_balanced(self):
        entries = load_all()['changelog']['entries']
        versions = [entry['version'] for entry in entries]
        self.assertEqual(len(versions), len(set(versions)))
        self.assertEqual(versions[:2], ['1.35.0', '1.34.0'])
        self.assertEqual(versions[0], '1.35.0')
        self.assertEqual(entries[0]['date'], '2027-01-02')
        for entry in entries:
            self.assertEqual(len(entry['changes']['de']), len(entry['changes']['en']))
        for entry in load_all()['news']['entries']:
            self.assertEqual(len(entry['de']['body']), len(entry['en']['body']))

    def test_statistic_consistency_detects_wrong_counts(self):
        stats = load_all()['statistics']['statistics']
        good_de = ('<dd>60 Vorlagen aus 20 Branchen, 20 Farbstile und 15 Designfamilien, '
                   '16 Module und 2 Sprachen.</dd>')
        self.assertEqual(check_versions.statistic_mismatches(good_de, 'de', stats), [])
        bad_de = '<p>60 Vorlagen, 21 Branchen, 19 Farbstile, 14 Designfamilien, 15 Module, 3 Sprachen</p>'
        self.assertEqual(len(check_versions.statistic_mismatches(bad_de, 'de', stats)), 5)
        good_en = ('<p>60 templates from 20 industries, 20 colour schemes, '
                   '15 design families, 16 modules and 2 languages.</p>')
        self.assertEqual(check_versions.statistic_mismatches(good_en, 'en', stats), [])
        bad_en = '<p>60 templates from 20 industries, 20 colour schemes, 15 design families, 15 modules, 2 languages</p>'
        self.assertEqual(len(check_versions.statistic_mismatches(bad_en, 'en', stats)), 1)

    def test_news_categories_are_valid_and_assigned(self):
        news = load_all()['news']
        self.assertEqual(news['categories'], ['Faltora', 'Portfolio', 'Infrastruktur'])
        self.assertEqual({entry['category'] for entry in news['entries']},
                         {'Faltora', 'Portfolio', 'Infrastruktur'})

    def test_portfolio_version_bump_dry_run_and_double_protection(self):
        current = load_all()['portfolioVersion']
        data = json.loads(json.dumps(current))
        data['history'] = [item for item in data['history']
                           if item['version'] in ('1.00.0', '1.01.0', '1.02.0')]
        data['version'] = '1.02.0'
        self.assertEqual(bump.next_version('1.00.0'), '1.01.0')
        updated = bump.bump_data(data, 'P-AW06', 'Nächstes Paket', '2027-01-02',
                                 benefit_de='Nutzen auf Deutsch', benefit_en='Benefit in English')
        self.assertEqual(updated['version'], '1.03.0')
        self.assertEqual(updated['history'][-1]['package'], 'P-AW06')
        self.assertEqual(updated['history'][-1]['benefit'], {'de': 'Nutzen auf Deutsch', 'en': 'Benefit in English'})
        self.assertEqual(data['version'], '1.02.0')
        with self.assertRaises(ContentError):
            bump.bump_data(data, 'P-AW05', 'Doppelt', '2027-01-02', benefit_de='x', benefit_en='y')
        duplicate_version = json.loads(json.dumps(data))
        duplicate_version['history'][-1]['version'] = '1.03.0'
        with self.assertRaises(ContentError):
            bump.bump_data(duplicate_version, 'P-AW07', 'Doppelt', '2027-01-02', benefit_de='x', benefit_en='y')
        with self.assertRaises(ContentError):
            bump.bump_data(data, 'P-AW06', 'Ohne Nutzen', '2027-01-02')
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'portfolio-version.json'
            path.write_text(json.dumps(data))
            before = path.read_text()
            with mock.patch.object(site_content, 'CONTENT', Path(directory)), \
                    mock.patch.object(bump, 'VERSION_FILE', path):
                with mock.patch.object(bump, 'load_portfolio_version', return_value=data):
                    args = ['--package', 'P-AW06', '--summary', 'Test', '--date', '2027-01-02',
                            '--benefit-de', 'Nutzen DE', '--benefit-en', 'Benefit EN']
                    self.assertEqual(bump.main([*args, '--dry-run']), 0)
                    self.assertEqual(path.read_text(), before)
                    self.assertEqual(bump.main([*args, '--apply']), 0)
                    written = json.loads(path.read_text())
                    self.assertEqual(written['version'], '1.03.0')
                    self.assertEqual(written['history'][-1]['package'], 'P-AW06')
                    self.assertEqual(written['history'][-1]['benefit']['de'], 'Nutzen DE')
        self.assertEqual(portfolio_version(), '1.25.0')
        self.assertEqual(bump.main(['--package', 'P-AW06', '--summary', 'x', '--benefit-de', 'x',
                                    '--benefit-en', 'x', '--dry-run', '--apply']), 2)

    def test_sitemap_entries_include_news_changelog_timeline_and_language_alternates(self):
        entries = sitemap_entries() + build_changelog.sitemap_entries() + build_projects.sitemap_entries()
        locs = [entry['loc'] for entry in entries]
        self.assertEqual(len(locs), len(set(locs)))
        for path in news_paths():
            self.assertIn('https://agutroil.github.io' + path, locs)
        for path in build_changelog.changelog_paths():
            self.assertIn('https://agutroil.github.io' + path, locs)
        for path in projects_paths():
            self.assertIn('https://agutroil.github.io' + path, locs)
        self.assertIn('https://agutroil.github.io' + timeline_url('de'), locs)
        self.assertIn('https://agutroil.github.io' + timeline_url('en'), locs)
        for entry in entries:
            self.assertEqual(set(entry['alternates']), {'de', 'en', 'x-default'})
            self.assertIn(entry['loc'], locs)
            for href in entry['alternates'].values():
                self.assertIn(href, locs)

    def test_timeline_is_static_and_grouped_by_year(self):
        for locale in ('de', 'en'):
            path = timeline_url(locale)
            self.assertIn(path, news_paths())
            html = build_news._timeline(locale)
            prefix = 'jahr' if locale == 'de' else 'year'
            for entry in sorted_news():
                self.assertIn(entry[locale]['title'], html)
                self.assertIn(news_url(entry['id'], locale), html)
            for year in {entry['date'][:4] for entry in sorted_news()}:
                self.assertIn(f'id="{prefix}-{year}"', html)
                self.assertIn(f'href="#{prefix}-{year}"', html)
            self.assertIn('news-category', html)

    def test_rss_feeds_have_all_fields_per_language(self):
        import xml.etree.ElementTree as ET
        for locale in ('de', 'en'):
            feed = ET.fromstring(build_news._feed(locale))
            self.assertEqual(feed.tag, 'rss')
            channel = feed.find('channel')
            items = channel.findall('item')
            self.assertEqual(len(items), len(sorted_news()))
            self.assertEqual(channel.findtext('link'), 'https://agutroil.github.io' + archive_url(locale))
            for item, entry in zip(items, sorted_news()):
                content = entry[locale]
                link = 'https://agutroil.github.io' + news_url(entry['id'], locale)
                self.assertEqual(item.findtext('title'), content['title'])
                self.assertEqual(item.findtext('link'), link)
                self.assertEqual(item.findtext('guid'), link)
                self.assertEqual(item.findtext('description'), content['summary'])
                self.assertEqual(item.findtext('category'), entry['category'])
                self.assertTrue(item.findtext('pubDate'))
        self.assertEqual(portfolio_version(), '1.25.0')
        self.assertEqual(feed_url('de'), '/neuigkeiten/feed.xml')
        self.assertEqual(feed_url('en'), '/en/news/feed.xml')

    def test_confirmed_statistics(self):
        values = {item['key']: item['value'] for item in load_all()['statistics']['statistics']}
        self.assertEqual(values, {'templates': 60, 'industries': 20, 'colorStyles': 20,
                                  'designFamilies': 15, 'modules': 16, 'languages': 2})

    def test_four_documented_news_entries_with_bilingual_text(self):
        entries = load_all()['news']['entries']
        self.assertEqual([entry['id'] for entry in entries], [
            'faltora-1-28-1-darstellung', 'faltora-zentrale-versionsverwaltung',
            'portfolio-designbibliothek', 'update-architekturkonzept'])
        for entry in entries:
            for locale in ('de', 'en'):
                self.assertTrue(entry[locale]['title'])
                self.assertTrue(entry[locale]['summary'])
                self.assertTrue(entry[locale]['body'])

    def test_only_documented_entry_has_an_image(self):
        entries = load_all()['news']['entries']
        self.assertIsNotNone(entries[0]['image'])
        self.assertEqual(entries[0]['image']['de'], '/assets/faltora-studio/1.28.1/de/01-dashboard.webp')
        self.assertEqual(entries[0]['image']['en'], '/assets/faltora-studio/1.28.1/en/01-dashboard.webp')
        self.assertTrue(all(entry['image'] is None for entry in entries[1:]))

    def test_package_ids_follow_documented_form(self):
        for entry in load_all()['versions']['entries']:
            self.assertRegex(entry['packageId'], r'^faltora-\d{4}-\d{3}$')

    def test_invalid_content_fails_instead_of_fallback(self):
        broken = {'schemaVersion': 1, 'entries': [{'id': 'x'}]}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'news.json'
            path.write_text(json.dumps(broken))
            with mock.patch.object(site_content, 'CONTENT', Path(directory)), \
                    mock.patch.object(site_content, '_load', return_value=broken):
                with self.assertRaises(ContentError):
                    site_content.load_news()

    def test_missing_file_fails(self):
        with mock.patch.object(site_content, 'CONTENT', Path('/nonexistent-content-dir')):
            with self.assertRaises(ContentError):
                site_content.load_versions()

    def test_changelog_content_has_confirmed_versions_and_news_links(self):
        entries = load_all()['changelog']['entries']
        versions = [entry['version'] for entry in entries]
        self.assertEqual(len(versions), 53)
        self.assertEqual(versions[0], '1.35.0')
        self.assertIn('1.34.0', versions)
        self.assertEqual(versions[-1], '0.1')
        self.assertIn('1.23.0', versions)
        self.assertNotIn('0.7.0', versions)
        self.assertIn('1.33.0', versions)
        self.assertIn('1.32.0', versions)
        self.assertIn('1.31.0', versions)
        self.assertIn('1.30.0', versions)
        newest = entries[0]
        self.assertEqual(newest['date'], '2027-01-02')
        self.assertEqual(newest['type'], 'feature')
        self.assertEqual(newest['summary']['de'], 'Editor: 33 Bausteine vereinheitlicht')
        self.assertEqual(newest['summary']['en'], 'Editor: 33 blocks standardised')
        self.assertIn('Alle 33 Bausteine', newest['changes']['de'][0])
        self.assertIn('All 33 blocks', newest['changes']['en'][0])
        by_version = {entry['version']: entry for entry in entries}
        self.assertIn('faltora-1-28-1-darstellung', by_version['1.28.1']['news'])
        self.assertIn('faltora-zentrale-versionsverwaltung', by_version['1.28.1']['news'])
        for entry in entries:
            self.assertIn(entry['type'], ('feature', 'fix'))
            self.assertRegex(entry['date'], r'^\d{4}-\d{2}-\d{2}$')
            self.assertTrue(entry['source'])
            self.assertIs(entry['reviewed'], True)
            for locale in ('de', 'en'):
                self.assertTrue(entry['summary'][locale])
                self.assertTrue(entry['changes'][locale])

    def test_changelog_pages_anchors_only_faltora_and_feed(self):
        for locale in ('de', 'en'):
            html = build_changelog._page(locale)
            self.assertEqual(html.count('class="changelog-entry"'), 53)
            self.assertIn('id="v1-35-0" open=""', html)
            self.assertIn('id="v1-34-0"', html)
            self.assertIn('id="v0-1"', html)
            self.assertIn('href="#major-1"', html)
            self.assertIn('href="#major-0"', html)
            markup = re.sub(r'<(style|script)\b.*?</\1>', '', html, flags=re.S | re.I)
            for forbidden in ('portfolio-versionen', 'portfolio-version', 'portfolio-1-',
                              'Portfolio 1.', 'Portfolio-Versionen', 'Portfolio versions'):
                self.assertNotIn(forbidden, markup)
            self.assertIn(build_changelog.changelog_feed_url(locale), html)
            feed = build_changelog._feed(locale)
            self.assertIn('<rss', feed)
            self.assertEqual(feed.count('<item>'), 53)
            self.assertNotIn('Portfolio 1.', feed)
            self.assertNotIn('#portfolio-', feed)
        self.assertIn('Alle belegten Faltora-Versionen im Überblick.', build_changelog._page('de'))
        self.assertIn('All documented Faltora versions at a glance.', build_changelog._page('en'))

    def test_nythara_redirect_has_german_footer_and_english_pages_keep_english_footer(self):
        root = Path(__file__).resolve().parents[1]
        nythara = (root / 'Nythara/index.html').read_text()
        self.assertIn('<html lang="de">', nythara)
        self.assertIn('aria-label="Fußnavigation"', nythara)
        self.assertIn('href="/changelog/#v1-35-0"', nythara)
        self.assertNotIn('href="/en/changelog/#v1-35-0"', nythara)
        markup = re.sub(r'<(style|script)\b.*?</\1>', '', nythara, flags=re.S | re.I)
        self.assertNotIn('site-footer-version', markup)
        self.assertNotIn('Portfolio 1.', markup)
        for name in ('en/index.html', 'en/news/index.html'):
            html = (root / name).read_text()
            self.assertIn('aria-label="Footer navigation"', html)
            self.assertIn('href="/en/changelog/#v1-35-0"', html)
            self.assertNotIn('href="/changelog/#v1-33-0"', html)
            markup = re.sub(r'<(style|script)\b.*?</\1>', '', html, flags=re.S | re.I)
            self.assertNotIn('site-footer-version', markup)
            self.assertNotIn('Portfolio 1.', markup)

    def test_homepage_shows_two_newest_and_archive_paths(self):
        for locale in ('de', 'en'):
            html = render_home_news(locale)
            self.assertEqual(html.count('class="news-card"'), 2)
            self.assertIn(f'href="{archive_url(locale)}"', html)
            for entry in sorted_news()[:2]:
                self.assertIn(f'href="{news_url(entry["id"], locale)}"', html)
            self.assertNotIn(news_url(sorted_news()[-1]['id'], locale), html)
        self.assertIn('/neuigkeiten/', news_paths())
        self.assertIn('/en/news/', news_paths())


class ProjectContentTests(unittest.TestCase):
    def test_projects_are_publicly_evidenced_and_bilingual(self):
        projects = load_all()['projects']['projects']
        self.assertEqual([project['slug'] for project in projects], ['faltora', 'agutroil'])
        for project in projects:
            for locale in ('de', 'en'):
                self.assertTrue(project['summary'][locale])
                self.assertTrue(project['what'][locale])
                self.assertTrue(project['users'][locale])
                self.assertTrue(project['statusText'][locale])
                self.assertTrue(project['tech'][locale])
                self.assertTrue(project['capabilities'][locale])
                self.assertTrue(project['links'][locale])
        faltora = projects[0]
        self.assertEqual(faltora['status'], 'in-progress')
        self.assertEqual(faltora['version'], '1.35.0')
        self.assertEqual(faltora['date'], '2027-01-02')
        self.assertEqual(len(faltora['gallery']['de']), 9)
        self.assertEqual(len(faltora['gallery']['en']), 9)
        agutroil = projects[1]
        self.assertEqual(agutroil['links']['de'][0]['href'], '/changelog/#v1-35-0')
        self.assertEqual(agutroil['links']['en'][0]['href'], '/en/changelog/#v1-35-0')
        for locale in ('de', 'en'):
            self.assertNotIn('Portfolio 1.', agutroil['statusText'][locale])
            self.assertNotIn('Portfolio-Versionen', agutroil['capabilities'][locale])
            self.assertNotIn('portfolio versions', agutroil['capabilities'][locale])
            overview = build_projects._overview(locale)
            detail = build_projects._detail(agutroil, locale)
            self.assertNotIn('Portfolio 1.', overview)
            self.assertNotIn('Portfolio 1.', detail)
            self.assertNotIn('Version 1.05.0', overview)
            import re
            detail_visible = re.sub(r'<script.*?</script>', '', detail, flags=re.S)
            self.assertNotIn('Version 1.', detail_visible)
            self.assertIn('/changelog/#v1-35-0' if locale == 'de' else '/en/changelog/#v1-35-0', detail)

    def test_project_overview_filter_sort_structure_and_feeds(self):
        from check_website import Document
        import xml.etree.ElementTree as ET
        for locale in ('de', 'en'):
            html = build_projects._overview(locale)
            doc = Document(html)
            self.assertEqual(doc.headings.count(1), 1)
            self.assertIn('id="projects-filters"', html)
            self.assertIn('id="projects-status"', html)
            self.assertIn('id="projects-sort"', html)
            self.assertIn('id="projects-search"', html)
            for project in load_all()['projects']['projects']:
                self.assertIn(f'href="{project_url(project["slug"], locale)}"', html)
                self.assertIn(f'data-status="{project["status"]}"', html)
                self.assertIn(f'data-modified="{project["lastModified"]}"', html)
            graph = json.loads(doc.scripts[0]['text'])['@graph']
            page = next(node for node in graph if node.get('@type') == 'CollectionPage')
            self.assertEqual(page['inLanguage'], locale)
            self.assertEqual(page['mainEntity']['@type'], 'ItemList')
            self.assertEqual(page['mainEntity']['numberOfItems'], 2)
            feed = ET.fromstring(build_projects._feed(locale))
            channel = feed.find('channel')
            self.assertEqual(channel.findtext('link'), 'https://agutroil.github.io' + projects_index_url(locale))
            self.assertEqual(len(channel.findall('item')), 3)
            self.assertEqual(html.count('type="application/rss+xml"'), 1)

    def test_project_details_have_structured_data_gallery_and_dimensions(self):
        from check_website import Document
        for project in load_all()['projects']['projects']:
            for locale in ('de', 'en'):
                html = build_projects._detail(project, locale)
                doc = Document(html)
                self.assertEqual(doc.headings.count(1), 1)
                self.assertEqual(doc.canonicals, ['https://agutroil.github.io' + project_url(project['slug'], locale)])
                self.assertTrue(doc.images)
                for image in doc.images:
                    self.assertTrue(int(image['width']) > 0 and int(image['height']) > 0)
                    self.assertTrue(image.get('alt'))
                graph = json.loads(doc.scripts[0]['text'])['@graph']
                self.assertTrue(any(node.get('@type') in ('SoftwareApplication', 'CreativeWork') for node in graph))
                self.assertTrue(any(node.get('@type') == 'BreadcrumbList' for node in graph))
                if project['slug'] == 'faltora':
                    self.assertEqual(html.count('class="project-shot"'), 9)
                    app = next(node for node in graph if node.get('@type') == 'SoftwareApplication')
                    self.assertEqual(app['softwareVersion'], '1.35.0')
                    self.assertEqual(app['dateModified'], '2027-01-02')

    def test_responsive_images_have_srcset_and_variants(self):
        from site_assets import responsive_srcset
        projects = load_all()['projects']['projects']
        for project in projects:
            for locale in ('de', 'en'):
                html = build_projects._overview(locale)
                self.assertIn('srcset=', html)
            src = project['image']['de']
            srcset = responsive_srcset(src, (640, 960, 1280))
            self.assertIn(srcset.split(',')[0].split()[-1], ('640w',))
        for shot in projects[0]['gallery']['de']:
            srcset = responsive_srcset(shot['src'], (640, 1280))
            self.assertIn('-640.webp 640w', srcset)
            self.assertIn('-1280.webp 1280w', srcset)
            path = Path(__file__).resolve().parents[1] / shot['src'].lstrip('/')
            self.assertTrue(Path(str(path.with_suffix('')) + '-640.webp').is_file())
            self.assertTrue(Path(str(path.with_suffix('')) + '-1280.webp').is_file())


    def test_layout_reservation_and_image_loading_attributes(self):
        import re
        root = Path(__file__).resolve().parents[1]
        project = next(p for p in load_all()['projects']['projects'] if p['slug'] == 'faltora')
        news_entry = load_all()['news']['entries'][0]
        for locale in ('de', 'en'):
            overview = build_projects._overview(locale)
            form = re.search(r'<form[^>]*projects-filters[^>]*>', overview).group(0)
            self.assertNotIn('hidden', form)
            self.assertEqual(overview.count('fetchpriority="high"'), 1)
            self.assertIn('loading="eager" fetchpriority="high"', overview)
            self.assertIn('loading="lazy"', overview)
            self.assertIn('style="aspect-ratio:', overview)
            detail = build_projects._detail(project, locale)
            self.assertEqual(detail.count('fetchpriority="high"'), 1)
            self.assertIn('sizes="(max-width: 640px) 95vw, 90vw"', detail)
            self.assertIn('style="aspect-ratio: 1920 / 1080"', detail)
            archive = build_news._archive(locale)
            form = re.search(r'<form[^>]*news-filters[^>]*>', archive).group(0)
            self.assertNotIn('hidden', form)
            self.assertNotIn('fetchpriority="high"', archive)
            self.assertIn('style="aspect-ratio:', archive)
            news_detail = build_news._detail(news_entry, locale)
            self.assertEqual(news_detail.count('fetchpriority="high"'), 1)
            self.assertIn('style="aspect-ratio:', news_detail)
            changelog = build_changelog._page(locale)
            form = re.search(r'<form[^>]*changelog-filters[^>]*>', changelog).group(0)
            self.assertNotIn('hidden', form)
        for name in ('assets/projects-catalog.js', 'assets/changelog.js', 'assets/news.js'):
            self.assertNotIn('form.hidden', (root / name).read_text())
        gallery = (root / 'assets/studio-gallery.js').read_text()
        self.assertIn('image.srcset = candidates', gallery)
        self.assertIn('image.sizes = "95vw"', gallery)
        for name in ('index.html', 'en/index.html'):
            html = (root / name).read_text()
            for ident in ('filters', 'all'):
                tag = re.search(rf'<[^>]*id="{ident}"[^>]*>', html).group(0)
                self.assertNotIn('hidden', tag)
            self.assertIn('style="aspect-ratio: 560 / 700"', html)
            self.assertEqual(html.count('fetchpriority="high"'), 1)


class BuiltContentTests(unittest.TestCase):
    def test_versions_and_statistics_match_built_html(self):
        errors = check_versions.run_checks()
        self.assertEqual(errors, [])

    def test_search_engine_audit_has_no_findings(self):
        import check_seo
        summary, errors = check_seo.audit()
        self.assertEqual(errors, [])
        self.assertEqual(summary['pages_checked'], 30)
        self.assertEqual(summary['sitemap_urls'], 24)

    def test_accessibility_audit_has_no_findings(self):
        import check_accessibility
        summary, errors, _ = check_accessibility.audit()
        self.assertEqual(errors, [])
        self.assertEqual(summary['pages_checked'], 30)
        self.assertEqual(summary['contrast_pairs'], 41)
        self.assertEqual(summary['contrast_failures_after'], 0)


if __name__ == '__main__':
    unittest.main()
