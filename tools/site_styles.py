"""Inline minified CSS into generated pages to remove render-blocking requests."""
from __future__ import annotations

import posixpath
import re

from site_assets import ROOT

_CSS_URL = re.compile(r'url\(\s*([\'"]?)([^)\'"]+)\1\s*\)')


def _rewrite_url(match: re.Match[str]) -> str:
    quote, value = match.group(1), match.group(2).strip()
    if value.startswith(('data:', 'http:', 'https:', '//', '/', '#')):
        return match.group(0)
    resolved = posixpath.normpath(posixpath.join('/assets', value))
    return f'url({quote}{resolved}{quote})'


def inline_css(*names: str) -> str:
    """Return one <style> block with the given CSS files in order.

    Relative url() references are rewritten to root-relative /assets paths so
    the same rules work from any route. Source names stay as comments for
    provenance and regression checks.
    """
    blocks = []
    for name in names:
        path = ROOT / 'assets' / name
        css = path.read_text(encoding='utf-8').strip()
        css = _CSS_URL.sub(_rewrite_url, css)
        blocks.append(f'/* /assets/{name} */\n{css}')
    return '<style>\n' + '\n'.join(blocks) + '\n    </style>'


HOME_CSS = ('night.min.css', 'projects.min.css', 'breeze.min.css',
            'footer-links.min.css', 'news.min.css', 'home-overview.css')
LIGHT_CSS = ('base.min.css', 'breeze.min.css', 'footer-links.min.css', 'news.min.css')
PROJECTS_CSS = (*LIGHT_CSS, 'projects-catalog.min.css')
CHANGELOG_CSS = (*LIGHT_CSS, 'changelog.min.css')
SEARCH_CSS = ('base.min.css', 'breeze.min.css', 'footer-links.min.css', 'search.min.css')
