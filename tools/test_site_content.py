"""Tests for the central content model, versions and news build."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import check_versions
import site_content
from build_news import archive_url, news_paths, render_home_news
from site_content import ContentError, load_all, news_url, sorted_news


class ContentTests(unittest.TestCase):
    def test_all_content_files_load_and_validate(self):
        content = load_all()
        self.assertEqual(set(content), {'versions', 'statistics', 'features', 'news',
                                        'changelog', 'milestones', 'roadmap'})
        self.assertEqual(content['versions']['startingPoint'], '1.28.1')
        self.assertEqual(content['versions']['historyFrom'], '1.27.0')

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

    def test_homepage_shows_three_newest_and_archive_paths(self):
        for locale in ('de', 'en'):
            html = render_home_news(locale)
            self.assertEqual(html.count('class="news-card"'), 3)
            self.assertIn(f'href="{archive_url(locale)}"', html)
            for entry in sorted_news()[:3]:
                self.assertIn(f'href="{news_url(entry["id"], locale)}"', html)
            self.assertNotIn(news_url(sorted_news()[-1]['id'], locale), html)
        self.assertIn('/neuigkeiten/', news_paths())
        self.assertIn('/en/news/', news_paths())


class BuiltContentTests(unittest.TestCase):
    def test_versions_and_statistics_match_built_html(self):
        errors = check_versions.run_checks()
        self.assertEqual(errors, [])


if __name__ == '__main__':
    unittest.main()
