"""Regression tests for the external fixes from 2749cd3 (P-AW25).

These tests fail when the light Faltora detail card, the oval portrait rules,
the RSS dialog assets or the generator hooks disappear. They also rebuild all
generated outputs in memory and require an empty diff against the working tree.
"""
from __future__ import annotations

from hashlib import sha256
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))

RSS_PAGES = (
    'projekte/index.html', 'en/projects/index.html',
    'neuigkeiten/index.html', 'neuigkeiten/verlauf/index.html',
    'en/news/index.html', 'en/news/timeline/index.html',
    'changelog/index.html', 'en/changelog/index.html',
)


class ExternalFixTests(unittest.TestCase):
    def test_faltora_detail_and_oval_portrait_rules(self) -> None:
        template = (ROOT / 'tools/templates/portfolio-home.html').read_text(encoding='utf-8')
        self.assertIn('class="wrap faltora-detail"', template)
        for name in ('index.html', 'en/index.html'):
            html = (ROOT / name).read_text(encoding='utf-8')
            self.assertIn('class="wrap faltora-detail"', html, name)
        css = (ROOT / 'assets/home-overview.css').read_text(encoding='utf-8')
        self.assertIn('.faltora-detail', css)
        self.assertRegex(css, r'\.sky\s+\.portrait\s*\{[^}]*border-radius\s*:\s*50%')
        self.assertRegex(css, r'\.sky\s+\.portrait\s*\{[^}]*overflow\s*:\s*hidden')
        picture_rule = r'\.sky\s+\.portrait\s+picture\s*,\s*\.sky\s+\.portrait\s+img\s*\{[^}]*'
        self.assertRegex(css, picture_rule + r'border-radius\s*:\s*inherit')
        self.assertRegex(css, picture_rule + r'overflow\s*:\s*hidden')

    def test_rss_assets_and_generator_hooks(self) -> None:
        for asset in ('assets/rss.css', 'assets/rss.js'):
            path = ROOT / asset
            self.assertTrue(path.is_file(), asset)
            self.assertGreater(path.stat().st_size, 0, asset)
        panel = (ROOT / 'tools/rss_panel.py').read_text(encoding='utf-8')
        self.assertIn('rss.css', panel)
        self.assertIn('rss.js', panel)
        self.assertIn('.xml">RSS', panel)
        for name in ('build_news.py', 'build_changelog.py', 'build_projects.py'):
            source = (ROOT / 'tools' / name).read_text(encoding='utf-8')
            self.assertIn('from rss_panel import rss_head', source, name)
            self.assertRegex(source, r'rss_head\s*\(\s*head\s*,\s*main\s*\)', name)
        site = (ROOT / 'tools/build_site.py').read_text(encoding='utf-8')
        self.assertIn('home-overview.css', site)
        self.assertIn('homepage_css_revision', site)
        revision = sha256((ROOT / 'assets/home-overview.css').read_bytes()).hexdigest()[:12]
        for name in ('index.html', 'en/index.html'):
            html = (ROOT / name).read_text(encoding='utf-8')
            match = re.search(r'/assets/home-overview\.css\?v=([0-9a-f]+)', html)
            self.assertIsNotNone(match, name)
            self.assertEqual(match.group(1), revision, name)
        for name in RSS_PAGES:
            html = (ROOT / name).read_text(encoding='utf-8')
            self.assertRegex(html, r'<a\b[^>]*href="[^"]*\.xml"[^>]*>\s*RSS')
            self.assertIn('/assets/rss.css', html, name)
            self.assertIn('/assets/rss.js', html, name)
        for name in ('index.html', 'en/index.html'):
            html = (ROOT / name).read_text(encoding='utf-8')
            self.assertNotIn('/assets/rss.css', html, name)
            self.assertNotIn('/assets/rss.js', html, name)

    def test_dry_rebuild_has_no_diff(self) -> None:
        from build_site import build_outputs as build_site_outputs
        from build_nythara_pages import build_outputs as build_codex_outputs
        outputs = build_site_outputs()
        outputs.update(build_codex_outputs())
        changed = []
        for path, expected in outputs.items():
            if not path.is_file() or path.read_text(encoding='utf-8') != expected:
                changed.append(str(path.relative_to(ROOT)))
        self.assertEqual(changed, [], f'Dry rebuild differs for {len(changed)} files')
        self.assertIn('class="wrap faltora-detail"', outputs[ROOT / 'index.html'])
        self.assertIn('class="wrap faltora-detail"', outputs[ROOT / 'en/index.html'])
        for name in RSS_PAGES:
            html = outputs[ROOT / name]
            self.assertIn('/assets/rss.css', html, name)
            self.assertIn('/assets/rss.js', html, name)


if __name__ == '__main__':
    unittest.main()
