"""Semantic checks for generated, JavaScript-independent Codex pages."""
from hashlib import sha256
import json
import unittest

from build_nythara_pages import DATA, ROOT, build_outputs, entity_key, slug
from check_website import Document


class StaticPageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.before = {p: sha256(p.read_bytes()).hexdigest() for p in DATA.glob('*.json')}
        cls.outputs = build_outputs()
        cls.aliases = json.loads(cls.outputs[DATA / 'permalinks.json'])

    def test_each_record_has_one_resolving_canonical_without_duplicate_alias_pages(self):
        meta = json.loads((DATA / 'metadata.json').read_text())
        keys = {}
        for category in meta['categories']:
            for entry in json.loads((DATA / (category['key'] + '.json')).read_text())['entries']:
                path = self.aliases[f'{entry["type"]}/{entry["id"]}']
                self.assertNotIn('#', path)
                self.assertIn(ROOT / path.lstrip('/') / 'index.html', self.outputs)
                keys.setdefault(entity_key(entry['type'], entry['id']), set()).add(path)
        self.assertTrue(all(len(paths) == 1 for paths in keys.values()))
        self.assertEqual(len({path for paths in keys.values() for path in paths}), len(keys))

    def test_legacy_entity_pages_redirect_to_personal_website(self):
        for path in set(self.aliases.values()):
            html = self.outputs[ROOT / path.lstrip('/') / 'index.html']
            doc = Document(html)
            self.assertIn('content="noindex, follow"', html, path)
            self.assertIn('content="0;url=/410.html"', html, path)
            self.assertIn('/410.html', doc.refs, path)
            self.assertNotIn('Mitternacht', html, path)
            self.assertEqual(doc.headings.count(1), 1, path)
            self.assertEqual(doc.canonicals, [], path)
            self.assertNotIn('nythara', html.lower(), path)
            self.assertNotIn('Nythara Codex</p>', html, path)

    def test_legacy_database_landing_redirects_to_personal_website(self):
        html = self.outputs[ROOT / 'Nythara/database/index.html']
        doc = Document(html)
        self.assertIn('content="noindex, follow"', html)
        self.assertIn('content="0;url=/410.html"', html)
        self.assertIn('/410.html', doc.refs)
        self.assertNotIn('Mitternacht', html)
        self.assertIn('Dieser Bereich ist nicht mehr verfügbar.', html)
        self.assertIn('410 Gone', html)
        self.assertEqual(doc.headings.count(1), 1)
        self.assertEqual(doc.canonicals, [])
        self.assertNotIn('nythara', html.lower())
        sitemap = self.outputs[ROOT / 'sitemap.xml']
        self.assertNotIn('https://agutroil.github.io/Nythara/', sitemap)
        self.assertNotIn('https://agutroil.github.io/Mitternacht/', sitemap)
        self.assertIn('https://agutroil.github.io/', sitemap)


    def test_build_preserves_public_source_json_and_slugs_use_stable_ids(self):
        self.assertEqual(self.before, {p: sha256(p.read_bytes()).hexdigest() for p in DATA.glob('*.json')})
        self.assertEqual(slug('enemy_briarling'), 'briarling')
        self.assertEqual(slug('world_moonroot_sanctum'), 'moonroot-sanctum')
        self.assertEqual(slug('weapon_warden_blade'), 'warden-blade')


if __name__ == '__main__': unittest.main()
