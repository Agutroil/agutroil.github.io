"""Small shared fragments for the buildless portfolio and generated Codex."""
from html import escape
import re
from string import Template
from site_assets import ROOT


def database_book() -> str:
    """Return a self-contained, project-neutral database icon."""
    return '<svg class="database-button-icon" viewBox="0 0 24 24" width="26" height="26" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><ellipse cx="12" cy="5" rx="8" ry="3"></ellipse><path d="M4 5v14c0 1.7 3.6 3 8 3s8-1.3 8-3V5"></path><path d="M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"></path></svg>'


def screenshot_dialog(language: str = 'en') -> str:
    """The portfolio no longer contains an old-game screenshot gallery."""
    return ''

def footer(language: str = 'en', revision: str = '') -> str:
    german = language == 'de'
    rendered = Template((ROOT / 'tools/templates/site-footer.html').read_text()).substitute(
        navigation_label='Fußnavigation' if german else 'Footer navigation',
        home_label='Startseite' if german else 'Home',
        projects_label='Projekte' if german else 'Projects',
        database_label='Datenbank' if german else 'Database',
        detail=f'<span id="footer-source">Game Data Revision: {escape(revision)}</span>' if revision else '')
    return '\n'.join(line.rstrip() for line in rendered.splitlines()) + '\n'
