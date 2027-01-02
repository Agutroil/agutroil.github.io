"""Regression tests for the external fixes from 2749cd3 (P-AW25).

These tests fail when the light Faltora detail card, the oval portrait rules,
the HTML feed preview pages or the generator hooks disappear. They also rebuild
all generated outputs in memory and require an empty diff against the working tree.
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

    def test_feed_preview_pages_and_removed_legacy_assets(self) -> None:
        for asset in ('assets/rss.css', 'assets/rss.js', 'assets/feed.xsl', 'assets/feed.css',
                      'tools/rss_panel.py', 'tools/feed_xsl.py'):
            self.assertFalse((ROOT / asset).exists(), asset)
        previews = ('projekte/feed/index.html', 'en/projects/feed/index.html',
                    'neuigkeiten/feed/index.html', 'en/news/feed/index.html',
                    'changelog/feed/index.html', 'en/changelog/feed/index.html')
        for name in previews:
            html = (ROOT / name).read_text(encoding='utf-8')
            self.assertIn('class="feed-address"', html, name)
            self.assertIn('type="application/rss+xml"', html, name)
            self.assertNotIn('<script', html, name)
            self.assertNotIn('<?xml-stylesheet', html, name)
        for name in RSS_PAGES:
            html = (ROOT / name).read_text(encoding='utf-8')
            self.assertRegex(html, r'<a\b[^>]*href="[^"]*/feed/"[^>]*>\s*(?:RSS|Feed)')
            self.assertNotRegex(html, r'<a\b[^>]*href="[^"]*\.xml"[^>]*>\s*(?:RSS|Feed)')
            self.assertNotIn('/assets/rss.css', html, name)
            self.assertNotIn('/assets/rss.js', html, name)
        for name in ('build_news.py', 'build_changelog.py', 'build_projects.py'):
            source = (ROOT / 'tools' / name).read_text(encoding='utf-8')
            self.assertNotIn('rss_panel', source, name)
            self.assertNotIn('feed_xsl', source, name)
        site = (ROOT / 'tools/build_site.py').read_text(encoding='utf-8')
        self.assertIn('home-overview.css', site)
        self.assertIn('homepage_css_revision', site)
        self.assertIn('build_feed_pages', site)
        revision = sha256((ROOT / 'assets/home-overview.css').read_bytes()).hexdigest()[:12]
        for name in ('index.html', 'en/index.html'):
            html = (ROOT / name).read_text(encoding='utf-8')
            match = re.search(r'/assets/home-overview\.css\?v=([0-9a-f]+)', html)
            self.assertIsNotNone(match, name)
            self.assertEqual(match.group(1), revision, name)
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
            self.assertNotIn('/assets/rss.css', html, name)
            self.assertNotIn('/assets/rss.js', html, name)
        for name in ('projekte/feed/index.html', 'en/projects/feed/index.html',
                     'neuigkeiten/feed/index.html', 'en/news/feed/index.html',
                     'changelog/feed/index.html', 'en/changelog/feed/index.html'):
            self.assertIn(ROOT / name, outputs)
            self.assertIn('class="feed-address"', outputs[ROOT / name])


if __name__ == '__main__':
    unittest.main()
