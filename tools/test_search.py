"""Tests for the static site search index and search pages."""
import json
import unittest
from pathlib import Path

import build_search
from build_search import entry_matches, fold_text, terms_of
from site_content import portfolio_version

ROOT = Path(__file__).resolve().parent.parent


class SearchTests(unittest.TestCase):
    def setUp(self):
        self.payload = json.loads((ROOT / 'assets/search-index.json').read_text(encoding='utf-8'))
        self.entries = self.payload['entries']

    def test_normalization_and_word_prefix_matching(self):
        self.assertEqual(fold_text('Über'), 'uber')
        self.assertEqual(fold_text('Große'), 'grosse')
        self.assertEqual(fold_text('Straße'), 'strasse')
        self.assertEqual(terms_of('  Über  Groß '), ['uber', 'gross'])
        self.assertTrue(entry_matches({'title': 'Faltora', 'text': 'Eine Straße'}, 'falt'))
        self.assertFalse(entry_matches({'title': 'Faltora', 'text': 'Eine Straße'}, 'ora'))
        self.assertTrue(entry_matches({'title': 'Faltora', 'text': 'Eine Straße'}, 'strasse'))

    def test_index_fields_languages_and_required_pages(self):
        self.assertEqual(self.payload['schemaVersion'], 1)
        self.assertEqual(self.payload['portfolioVersion'], portfolio_version())
        self.assertEqual(self.payload['languages'], ['de', 'en'])
        self.assertGreater(len(self.entries), 100)
        required = {'id', 'title', 'description', 'heading', 'excerpt', 'text',
                    'category', 'language', 'url', 'anchor'}
        paths = set()
        for entry in self.entries:
            self.assertTrue(required <= set(entry))
            self.assertIn(entry['language'], ('de', 'en'))
            self.assertIn('#', entry['url'])
            self.assertEqual(entry['url'].split('#', 1)[1], entry['anchor'])
            self.assertNotIn('/404', entry['url'])
            paths.add(entry['url'].split('#', 1)[0])
        for path in ('/', '/en/', '/projekte/', '/en/projects/', '/projekte/faltora/',
                     '/projekte/agutroil/', '/changelog/', '/en/changelog/', '/neuigkeiten/',
                     '/en/news/', '/neuigkeiten/verlauf/', '/en/news/timeline/',
                     '/impressum.html', '/datenschutz.html', '/legal-notice.html', '/privacy.html'):
            self.assertIn(path, paths)
        self.assertFalse(any(entry['category'] in ('Dokumentation', 'Documentation') for entry in self.entries))
        for term in ('nythara', 'drakthar', 'mythara', 'autoabenteuer', 'sonnental'):
            self.assertFalse(any(term in (entry['title'] + ' ' + entry['text']).casefold() for entry in self.entries), term)

    def test_normalized_queries_find_terms(self):
        for query in ('uber', 'grosse', 'strasse', 'barrierefrei', 'DSGVO', 'templates', 'GDPR'):
            self.assertTrue(any(entry_matches(entry, query) for entry in self.entries), query)

    def test_search_pages_include_form_fallback_anchors_and_live_region(self):
        for path in ('suche/index.html', 'en/search/index.html'):
            html = (ROOT / path).read_text(encoding='utf-8')
            self.assertIn('method="get"', html)
            self.assertIn('name="q"', html)
            self.assertIn('aria-live="polite"', html)
            self.assertIn('id="search-progress"', html)
            self.assertIn('id="search-fallback"', html)
            for anchor in [f'buchstabe-{letter}' for letter in 'abcdefghijklmnopqrstuvwxyz'] + ['ziffern']:
                self.assertIn(f'id="{anchor}"', html)
                self.assertIn(f'href="#{anchor}"', html)

    def test_sitemap_entries_for_both_search_pages(self):
        entries = build_search.sitemap_entries()
        self.assertEqual({entry['loc'] for entry in entries},
                         {'https://agutroil.github.io/suche/', 'https://agutroil.github.io/en/search/'})
        for entry in entries:
            self.assertEqual(set(entry['alternates']), {'de', 'en', 'x-default'})
            self.assertEqual(entry['alternates']['x-default'], 'https://agutroil.github.io/suche/')


if __name__ == '__main__':
    unittest.main()
