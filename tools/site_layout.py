"""Small shared fragments for the buildless portfolio and generated Codex."""
from html import escape
import re
from string import Template
from site_assets import ROOT
from site_content import changelog_current_url


def database_book() -> str:
    """Return a self-contained, project-neutral database icon."""
    return '<svg class="database-button-icon" viewBox="0 0 24 24" width="26" height="26" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><ellipse cx="12" cy="5" rx="8" ry="3"></ellipse><path d="M4 5v14c0 1.7 3.6 3 8 3s8-1.3 8-3V5"></path><path d="M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"></path></svg>'


def screenshot_dialog(language: str = 'en') -> str:
    """The portfolio no longer contains an old-game screenshot gallery."""
    return ''

def footer(language: str = 'en', revision: str = '', de_url: str | None = None,
           en_url: str | None = None, current: str = '') -> str:
    """Shared footer for every page: same links and language switch everywhere."""
    german = language == 'de'
    rendered = Template((ROOT / 'tools/templates/site-footer.html').read_text()).substitute(
        navigation_label='Fußnavigation' if german else 'Footer navigation',
        language_label='Sprache' if german else 'Language',
        home_url='/' if german else '/en/',
        home_label='Startseite' if german else 'Home',
        news_url='/neuigkeiten/' if german else '/en/news/',
        news_label='Neuigkeiten' if german else 'News',
        projects_url='/projekte/' if german else '/en/projects/',
        projects_label='Projekte' if german else 'Projects',
        changelog_url=changelog_current_url('de' if german else 'en'),
        changelog_label='Changelog',
        search_url='/suche/' if german else '/en/search/',
        search_label='Suche' if german else 'Search',
        search_current=' aria-current="page"' if current == 'search' else '',
        legal_1_url='/impressum.html' if german else '/legal-notice.html',
        legal_1_label='Impressum' if german else 'Legal notice',
        legal_2_url='/datenschutz.html' if german else '/privacy.html',
        legal_2_label='Datenschutz' if german else 'Privacy',
        de_url='/',
        en_url='/en/',
        de_current=' aria-current="page"' if german else '',
        en_current='' if german else ' aria-current="page"',
        detail=f'<span id="footer-source">Game Data Revision: {escape(revision)}</span>' if revision else '')
    return '\n'.join(line.rstrip() for line in rendered.splitlines()) + '\n'
