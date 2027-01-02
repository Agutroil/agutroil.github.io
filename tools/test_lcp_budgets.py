"""Tests for the P-AW30 LCP chain and derived desktop LCP budgets."""
from pathlib import Path
import re
import unittest

import check_performance as perf

ROOT = Path(__file__).resolve().parents[1]
PAGES = ('index.html', 'en/index.html', 'projekte/index.html', 'en/projects/index.html')
PORTRAIT_PRELOAD = (
    '<link rel="preload" as="image" type="image/avif" '
    'imagesrcset="/assets/anton-deister-profile-320.avif 320w, '
    '/assets/anton-deister-profile.avif 560w" '
    'imagesizes="(max-width: 640px) 180px, 220px" />'
)
PROJECT_PRELOADS = {
    'projekte/index.html': '/assets/faltora-studio/1.28.1/de/01-dashboard-640.avif 640w',
    'en/projects/index.html': '/assets/faltora-studio/1.28.1/en/01-dashboard-640.avif 640w',
}


def load(name: str) -> str:
    return (ROOT / name).read_text(encoding='utf-8')


class LcpChainTests(unittest.TestCase):
    def test_target_pages_inline_css_and_no_blocking_foreign_resources(self):
        for name in PAGES:
            with self.subTest(page=name):
                html = load(name)
                self.assertNotIn('rel="stylesheet"', html)
                self.assertIn('<style>', html)
                if name in ('index.html', 'en/index.html'):
                    self.assertIn('/* /assets/night.min.css */', html)
                    self.assertIn('/* /assets/home-overview.css */', html)
                else:
                    self.assertIn('/* /assets/base.min.css */', html)
                    self.assertIn('/* /assets/projects-catalog.min.css */', html)
                for tag in re.findall(r'<link\b[^>]*>', html):
                    if 'rel="preload"' not in tag:
                        continue
                    for url in re.findall(r'(?:href|imagesrcset)="([^"]+)"', tag):
                        self.assertTrue(url.startswith('/assets/'), url)
                scripts = re.findall(r'<script\b[^>]*\bsrc="([^"]+)"[^>]*>', html)
                self.assertTrue(scripts)
                for tag in re.findall(r'<script\b[^>]*\bsrc="[^"]+"[^>]*>', html):
                    self.assertIn('defer', tag)
                for src in scripts:
                    self.assertTrue(src.startswith('/assets/'), src)
                self.assertNotRegex(html, r'<script\b[^>]*src="https?://(?!agutroil\.github\.io)')

    def test_home_preloads_and_prioritises_portrait_lcp_image(self):
        for name in ('index.html', 'en/index.html'):
            with self.subTest(page=name):
                html = load(name)
                self.assertIn(PORTRAIT_PRELOAD, html)
                match = re.search(
                    r'<picture><source type="image/avif" srcset="([^"]*anton-deister-profile-320\.avif 320w[^"]*)"[^>]*/>'
                    r'<img\b([^>]*anton-deister-profile\.webp[^>]*)>', html)
                self.assertIsNotNone(match, name)
                img = match.group(2)
                self.assertIn('fetchpriority="high"', img)
                self.assertIn('loading="eager"', img)
                self.assertIn('sizes="(max-width: 640px) 180px, 220px"', img)
                self.assertEqual(html.count('fetchpriority="high"'), 1)

    def test_projects_overview_preloads_first_card_and_keeps_rest_lazy(self):
        for name, candidate in PROJECT_PRELOADS.items():
            with self.subTest(page=name):
                html = load(name)
                self.assertIn('<link rel="preload" as="image" type="image/avif" imagesrcset="', html)
                self.assertIn(candidate, html)
                cards = re.findall(
                    r'<a class="news-image project-card-image"[^>]*><picture>(.*?)</picture></a>', html, re.S)
                self.assertGreater(len(cards), 1, name)
                self.assertIn('fetchpriority="high"', cards[0])
                self.assertIn('loading="eager"', cards[0])
                self.assertIn(candidate.split(' ')[0], cards[0])
                for card in cards[1:]:
                    self.assertIn('loading="lazy"', card)
                    self.assertNotIn('fetchpriority="high"', card)
                self.assertEqual(html.count('fetchpriority="high"'), 1)

    def test_preloaded_candidates_exist_for_all_generated_pages_with_preload(self):
        for path in sorted(ROOT.rglob('*.html')):
            relative = path.relative_to(ROOT).as_posix()
            if relative.startswith(('tools/', 'Nythara/database/')):
                continue
            html = path.read_text(encoding='utf-8')
            for tag in re.findall(r'<link\b[^>]*rel="preload"[^>]*>', html):
                urls = re.findall(r'(?:href|imagesrcset)="([^"]+)"', tag)
                self.assertTrue(urls, relative)
                for value in urls:
                    for url in re.findall(r'(/assets/[^\s,]+)', value):
                        self.assertTrue((ROOT / url.lstrip('/')).is_file(), f'{relative}: {url}')


class BudgetOriginTests(unittest.TestCase):
    def test_desktop_lcp_budgets_derive_from_recorded_medians(self):
        self.assertEqual(set(perf.DESKTOP_LCP_MEDIANS_MS), set(perf.DESKTOP_BUDGETS))
        self.assertEqual(set(perf.DESKTOP_LCP_MEDIANS_MS), set(perf.URLS))
        for path, median in perf.DESKTOP_LCP_MEDIANS_MS.items():
            budget = perf.DESKTOP_BUDGETS[path]['lcp_ms']
            self.assertEqual(budget, perf.derive_desktop_lcp_budget(median), path)
            self.assertGreaterEqual(budget, median * (1 + perf.DESKTOP_LCP_SAFETY_MARGIN), path)
            self.assertEqual(budget % perf.DESKTOP_LCP_ROUNDING_MS, 0, path)
            self.assertGreaterEqual(budget - median, 100, path)

    def test_derivation_formula_rounds_up_to_50_ms(self):
        self.assertEqual(perf.derive_desktop_lcp_budget(532), 650)
        self.assertEqual(perf.derive_desktop_lcp_budget(900), 1100)
        self.assertEqual(perf.derive_desktop_lcp_budget(620), 750)
        self.assertEqual(perf.derive_desktop_lcp_budget(1), 50)

    def test_previous_desktop_lcp_ceilings_were_not_raised(self):
        previous = {
            '/': 1400, '/en/': 1250, '/changelog/': 1100, '/en/changelog/': 1100,
            '/projekte/': 1200, '/en/projects/': 1200, '/projekte/faltora/': 1300,
            '/en/projects/faltora/': 1300, '/neuigkeiten/': 1100, '/en/news/': 1100,
            '/suche/': 1250, '/en/search/': 1250, '/impressum.html': 800,
            '/legal-notice.html': 800, '/404.html': 950,
        }
        for path, old in previous.items():
            self.assertLessEqual(perf.DESKTOP_BUDGETS[path]['lcp_ms'], old, path)


if __name__ == '__main__':
    unittest.main()
