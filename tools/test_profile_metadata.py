"""Check public profile signals in both translations without a network request."""
from html.parser import HTMLParser
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
HOME = 'https://agutroil.github.io/'


class Head(HTMLParser):
    def __init__(self):
        super().__init__()
        self.meta = {}
        self.links = {}
        self.data = {}
        self.field = None

    def handle_starttag(self, tag, attrs):
        info = dict(attrs)
        if tag == 'meta':
            self.meta[info.get('name') or info.get('property')] = info.get('content')
        elif tag == 'link':
            href = info.get('href')
            if href:
                self.links[info.get('hreflang') or info.get('rel')] = href
        elif tag == 'title' or info.get('type') == 'application/ld+json':
            self.field = tag

    def handle_data(self, data):
        if self.field:
            self.data[self.field] = self.data.get(self.field, '') + data

    def handle_endtag(self, tag):
        if tag == self.field:
            self.field = None


class ProfileMetadata(unittest.TestCase):
    def test_identity(self):
        for path in ('', 'en/'):
            with self.subTest(path=path):
                head = Head()
                head.feed((ROOT / path / 'index.html').read_text().split('</head>')[0])
                self.assertEqual(head.links['canonical'], HOME + path)
                self.assertEqual(head.links['de'], HOME)
                self.assertEqual(head.links['en'], HOME + 'en/')
                self.assertNotIn('noindex', head.meta['robots'].lower())
                title = head.data['title'].strip()
                for name in ('Anton Deister', 'Agutroil'):
                    self.assertIn(name, title)
                    self.assertIn(name, head.meta['description'])
                for prefix in ('', 'og:', 'twitter:'):
                    self.assertNotRegex(head.meta[prefix + 'description'], r'<[^>]+>')
                graph = json.loads(head.data['script'])['@graph']
                nodes = {item['@type']: item for item in graph}
                profile = nodes['ProfilePage']
                self.assertEqual(profile['url'], HOME + path)
                self.assertEqual(profile['mainEntity']['@id'], nodes['Person']['@id'])
                self.assertEqual(nodes['Person']['name'], 'Anton Deister')
                self.assertEqual(nodes['Person']['alternateName'], 'Agutroil')
