#!/usr/bin/env python3
"""Read the local Faltora clone and keep portfolio version data in sync.

The tool reads core/version.php, docs/CHANGELOG.md, docs/PROJECT_STATUS.md and
docs/DEVELOPMENT_LOG.md from the local clone only. For a git clone it reads the
committed HEAD state, so uncommitted work is not published by accident. The
default is a dry run (--check); files are written only with --apply. Editorial
entries marked with "reviewed": true are never overwritten, and news entries
are never created or changed.

Only sourced Faltora fields are updated in projects.json and seo.json:
- project "faltora": version, date, lastModified;
- exact old/new version and date tokens inside statusText and changelog link
  labels (all other editorial wording stays byte-for-byte unchanged);
- changelog link anchors (including the portfolio project's changelog link);
- SEO changelog version and entry-count tokens in title and description.
Summaries, capabilities, screenshots, news, other SEO pages and all other
editorial text are never touched. Missing source files fail loudly.
"""
from __future__ import annotations

import argparse
from datetime import date, datetime
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
CONTENT_DIR = ROOT / 'tools/content'
DEFAULT_FALTORA = Path('/home/deister/Faltora')
RELEASE_FILE = ROOT / 'tools/faltora-freigabe.json'
SOURCE_FILES = ('core/version.php', 'docs/CHANGELOG.md',
                'docs/PROJECT_STATUS.md', 'docs/DEVELOPMENT_LOG.md')
VERSION_RE = re.compile(r'\d+\.\d+(?:\.\d+)?')
BANNED = re.compile(
    r'(?i)\b(?:CSRF|SHA-?256|PASS|FAIL|UNGEPR(?:Ü|UE)FT|Exitcode|Exit|Commit|'
    r'GitHub|Upload|Release|Protokoll|Fehlercode|Geheimnis(?:se)?|Passwort|'
    r'Token|Sicherheit|Speicherverhalten|Rechte?n?|Sperren|P-AW\d+)\b')
INTERNAL_ID = re.compile(r'\b(?:P|F|E)-?\d+(?:\.\d+)?[A-Za-z0-9]*\b')
PATH_RE = re.compile(
    r'(?:^|[\s(`])(?:core|admin|site|docs|tests|themes|scripts|tools|storage|lang|components)/|'
    r'\.(?:php|json|md|css|js|py|sh|sql)\b')
TITLE_PREFIX = re.compile(
    r'^(?:Sprint\s+[A-Z][A-Za-z0-9-]*\s*|P\d+\s+|F\d+[A-Za-z0-9]*\s+)')

# Small local glossary for deterministic draft English of new entries. Existing
# editorial entries are marked reviewed and never pass through this function.
TRANSLATIONS = {
    'neue testfunktion': 'new test function',
    'neue funktion für vorlagen': 'new feature for templates',
    'fehler behoben': 'fixed an error',
    'behoben': 'fixed',
    'verbessert': 'improved',
    'geändert': 'changed',
    'hinzugefügt': 'added',
    'entfernt': 'removed',
    'aktualisiert': 'updated',
    'unterstützt': 'supports',
    'vorlagen': 'templates',
    'vorlage': 'template',
    'oberfläche': 'interface',
    'darstellung': 'display',
    'ansicht': 'view',
    'suche': 'search',
    'filter': 'filter',
    'verwaltung': 'administration',
    'einrichtung': 'setup',
    'formulare': 'forms',
    'formular': 'form',
    'bilder': 'images',
    'medien': 'media',
    'sprachen': 'languages',
    'sprache': 'language',
    'englisch': 'English',
    'deutsch': 'German',
    'texte': 'texts',
    'inhalte': 'content',
    'sicherung': 'backup',
    'wiederherstellung': 'restore',
    'versionen': 'versions',
    'version': 'version',
    'funktionen': 'features',
    'funktion': 'feature',
    'module': 'modules',
    'modul': 'module',
    'tabellen': 'tables',
    'tabelle': 'table',
    'mobile': 'mobile',
    'desktop': 'desktop',
    'fehler': 'error',
    'neue': 'new',
    'neuer': 'new',
    'neuen': 'new',
    'neu': 'new',
    'und': 'and',
    'für': 'for',
    'mit': 'with',
    'wird': 'is',
    'werden': 'are',
    'sind': 'are',
    'ist': 'is',
    'auf': 'on',
    'von': 'of',
    'nicht': 'not',
    'auch': 'also',
    'alle': 'all',
    'beim': 'when',
    'nach': 'after',
    'über': 'via',
    'mehr': 'more',
    'nur': 'only',
    'der': 'the',
    'die': 'the',
    'das': 'the',
    'den': 'the',
    'dem': 'the',
    'ein': 'a',
    'eine': 'a',
    'einen': 'a',
    'zu': 'to',
    'im': 'in',
    'in': 'in',
}


class SyncError(RuntimeError):
    """Raised when the Faltora clone or a source file is missing or unreadable."""


def _version_key(version: str) -> tuple[int, int, int]:
    parts = [int(part) for part in version.split('.')]
    return tuple((parts + [0, 0, 0])[:3])


def _iso_date(value: str) -> str | None:
    value = value.strip()
    for fmt in ('%d.%m.%Y', '%Y-%m-%d', '%d.%m.%y'):
        try:
            return datetime.strptime(value, fmt).date().isoformat()
        except ValueError:
            continue
    return None


def _de_date(value: str) -> str:
    try:
        return date.fromisoformat(value).strftime('%d.%m.%Y')
    except (TypeError, ValueError):
        return value or ''


def _replace_version_tokens(value: str, old_version: str, new_version: str,
                            old_date: str = '', new_date: str = '') -> str:
    """Replace only exact sourced version/date tokens; keep all wording intact."""
    if not isinstance(value, str):
        return value
    if old_version and old_version != new_version:
        value = re.sub(r'(?<![\d.])' + re.escape(old_version) + r'(?![\d])', new_version, value)
    if old_date and new_date and old_date != new_date:
        value = value.replace(old_date, new_date)
        old_de, new_de = _de_date(old_date), _de_date(new_date)
        if old_de and new_de and old_de != new_de:
            value = value.replace(old_de, new_de)
    return value


def _replace_faltora_reference(value: str, old_version: str, new_version: str,
                               old_date: str = '', new_date: str = '') -> str:
    """Update only 'Faltora <version>' references and dates, never screenshot/other versions."""
    if not isinstance(value, str):
        return value
    if old_version and new_version and old_version != new_version:
        value = re.sub(r'(?<![\d.])Faltora\s+' + re.escape(old_version) + r'(?![\d])',
                       lambda match: match.group(0)[:-len(old_version)] + new_version, value)
    if old_date and new_date and old_date != new_date:
        value = value.replace(old_date, new_date)
        old_de, new_de = _de_date(old_date), _de_date(new_date)
        if old_de and new_de and old_de != new_de:
            value = value.replace(old_de, new_de)
    return value


def load_release_limit(path: str | Path | None = None) -> dict:
    """Read the approved Faltora release ceiling; the sync never raises it itself."""
    file = Path(path) if path is not None else RELEASE_FILE
    if not file.is_file():
        raise SyncError(f'Freigabegrenze fehlt: {file}')
    try:
        data = json.loads(file.read_text(encoding='utf-8'))
    except (OSError, ValueError) as error:
        raise SyncError(f'Freigabegrenze nicht lesbar: {error}') from error
    if not isinstance(data, dict):
        raise SyncError('Freigabegrenze muss ein JSON-Objekt sein')
    allowed = data.get('abgenommen_bis')
    stand = data.get('stand')
    quelle = data.get('quelle')
    if not isinstance(allowed, str) or not re.fullmatch(r'\d+\.\d+\.\d+', allowed):
        raise SyncError('Freigabegrenze: abgenommen_bis muss eine Version wie 1.31.0 sein')
    if not isinstance(stand, str):
        raise SyncError('Freigabegrenze: stand fehlt')
    try:
        date.fromisoformat(stand)
    except ValueError as error:
        raise SyncError(f'Freigabegrenze: stand ist kein ISO-Datum: {stand!r}') from error
    if not isinstance(quelle, str) or not quelle.strip():
        raise SyncError('Freigabegrenze: quelle fehlt')
    return {'abgenommen_bis': allowed, 'stand': stand, 'quelle': quelle.strip()}


def cap_version_data(version_data: dict, limit: str) -> dict:
    """Drop version history above the approved release limit."""
    limit_key = _version_key(limit)
    history = [item for item in version_data.get('history', [])
               if _version_key(item['version']) <= limit_key]
    current = version_data.get('version', '')
    if not current or _version_key(current) > limit_key:
        current = max((item['version'] for item in history), key=_version_key, default=limit)
    return {'version': current, 'history': history}


def content_above_limit(content_dir: str | Path, limit: str) -> list[str]:
    """Report existing portfolio content above the approved release ceiling."""
    content = Path(content_dir)
    limit_key = _version_key(limit)
    issues: list[str] = []
    versions_path = content / 'versions.json'
    if versions_path.is_file():
        data = json.loads(versions_path.read_text(encoding='utf-8'))
        if data.get('startingPoint') and _version_key(data['startingPoint']) > limit_key:
            issues.append(f'versions.json startingPoint {data["startingPoint"]} liegt oberhalb der Freigabegrenze {limit}.')
        for entry in data.get('entries', []):
            if _version_key(entry.get('version', '0.0.0')) > limit_key:
                issues.append(f'versions.json enthält Version {entry["version"]} oberhalb der Freigabegrenze {limit}.')
    changelog_path = content / 'changelog.json'
    if changelog_path.is_file():
        data = json.loads(changelog_path.read_text(encoding='utf-8'))
        for entry in data.get('entries', []):
            if _version_key(entry.get('version', '0.0.0')) > limit_key:
                issues.append(f'changelog.json enthält Version {entry["version"]} oberhalb der Freigabegrenze {limit}.')
    projects_path = content / 'projects.json'
    if projects_path.is_file():
        data = json.loads(projects_path.read_text(encoding='utf-8'))
        for project in data.get('projects', []):
            if project.get('id') == 'faltora' and _version_key(project.get('version', '0.0.0')) > limit_key:
                issues.append(f'projects.json Faltora {project["version"]} liegt oberhalb der Freigabegrenze {limit}.')
    return issues


def read_sources(faltora_root: str | Path, revision: str | None = None,
                 worktree: bool = False) -> tuple[dict[str, str], dict[str, str]]:
    """Return source file texts and source metadata. Never writes or uses network."""
    root = Path(faltora_root)
    if not root.is_dir():
        raise SyncError(f'Faltora-Klon nicht gefunden: {root}')
    use_git = (root / '.git').exists() and not worktree
    if use_git:
        rev = revision or 'HEAD'
        try:
            subprocess.run(['git', '-C', str(root), 'rev-parse', '--verify', rev],
                           check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            short = subprocess.check_output(
                ['git', '-C', str(root), 'rev-parse', '--short', rev],
                text=True, stderr=subprocess.DEVNULL).strip()
        except (OSError, subprocess.CalledProcessError) as error:
            raise SyncError(f'Faltora-Revision nicht lesbar: {rev} in {root}') from error
        files = {}
        for relative in SOURCE_FILES:
            try:
                files[relative] = subprocess.check_output(
                    ['git', '-C', str(root), 'show', f'{rev}:{relative}'],
                    text=True, stderr=subprocess.DEVNULL)
            except (OSError, subprocess.CalledProcessError) as error:
                raise SyncError(f'Faltora-Quelle fehlt im Stand {rev}: {relative}') from error
        meta = {'root': str(root), 'revision': rev, 'short': short, 'mode': 'git'}
        return files, meta
    files = {}
    for relative in SOURCE_FILES:
        path = root / relative
        if not path.is_file():
            raise SyncError(f'Faltora-Klon unvollständig: {path} fehlt')
        try:
            files[relative] = path.read_text(encoding='utf-8')
        except OSError as error:
            raise SyncError(f'Faltora-Quelle nicht lesbar: {path}') from error
    return files, {'root': str(root), 'revision': 'worktree', 'short': 'worktree', 'mode': 'worktree'}


def parse_version_php(text: str) -> dict:
    current_match = re.search(r"const\s+FT_APP_VERSION\s*=\s*'([^']+)'", text)
    current = current_match.group(1) if current_match else ''
    history = []
    pattern = re.compile(
        r"\[\s*'id'\s*=>\s*'([^']+)'\s*,\s*'kind'\s*=>\s*'([^']+)'\s*,\s*"
        r"'version'\s*=>\s*'([^']+)'\s*,\s*'previous'\s*=>\s*'([^']+)'\s*,\s*"
        r"'date'\s*=>\s*'([^']+)'\s*,\s*'title'\s*=>\s*'([^']*)'\s*\]")
    for match in pattern.finditer(text):
        entry_id, kind, version, previous, raw_date, title = match.groups()
        entry_date = _iso_date(raw_date)
        if entry_date is None:
            raise SyncError(f'Ungültiges Datum in core/version.php für {entry_id}: {raw_date!r}')
        history.append({'id': entry_id, 'kind': kind, 'version': version,
                        'previous': previous, 'date': entry_date, 'title': title})
    return {'version': current, 'history': history}


def parse_changelog(text: str) -> list[dict]:
    entries = []
    current = None
    section = None
    bullet = None
    lines = text.splitlines()
    index = 0
    while index < len(lines):
        line = lines[index]
        heading = re.match(r'^##\s+\[([^\]]+)\]\s*[–-]\s*(.*)$', line)
        if heading:
            version = heading.group(1).strip()
            rest = heading.group(2).strip()
            parts = [part.strip() for part in re.split(r'\s+[–-]\s+', rest, maxsplit=1)]
            raw_date = parts[0] if parts else ''
            title = parts[1] if len(parts) > 1 else ''
            entry_date = _iso_date(raw_date)
            current = {'version': version, 'raw_date': raw_date, 'date': entry_date,
                       'title': title, 'sections': [], 'line': index + 1}
            entries.append(current)
            section = None
            bullet = None
            index += 1
            continue
        if current is not None:
            section_match = re.match(r'^###\s+(.+?)\s*$', line)
            if section_match:
                section = {'heading': section_match.group(1).strip(), 'bullets': []}
                current['sections'].append(section)
                bullet = None
            elif (section is not None and not section['bullets']
                  and _section_language(section['heading']) == 'en'
                  and re.match(r'^\*\*[^*]+\*\*\s*$', line.strip())):
                section['title_en'] = line.strip().strip('*').strip()
            elif re.match(r'^\s*[-*]\s+', line):
                if section is None:
                    section = {'heading': '', 'bullets': []}
                    current['sections'].append(section)
                bullet = re.sub(r'^\s*[-*]\s+', '', line).strip()
                section['bullets'].append(bullet)
            elif line.startswith('## '):
                current = None
                section = None
                bullet = None
            elif line.strip() and bullet is not None and line.startswith((' ', '\t')):
                section['bullets'][-1] += ' ' + line.strip()
        index += 1
    return entries


def _strip_markdown(text: str) -> str:
    text = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', text)
    text = re.sub(r'\{\{[^}]+\}\}', '', text)
    def inline(match):
        inner = match.group(1)
        if re.search(r'[/\\]|\.(?:php|json|md|css|js|py|sh|sql)\b|\b(?:P|F|E)-?\d+\b|_', inner):
            return ''
        return inner
    text = re.sub(r'`([^`]*)`', inline, text)
    text = text.replace('**', '').replace('__', '')
    return text


def sanitize_text(text: str, max_length: int = 220) -> str:
    """Remove paths, internal IDs, error codes and protocol details from source text."""
    text = _strip_markdown(text)
    if BANNED.search(text) or PATH_RE.search(text) or INTERNAL_ID.search(text):
        return ''
    text = re.sub(r'\s+', ' ', text).strip(' -–—:')
    if not text:
        return ''
    if len(text) > max_length:
        cut = text[:max_length].rsplit(' ', 1)[0].rstrip('.,;:')
        text = cut + '…'
    return text


def translate_en(text: str) -> str:
    result = text
    for phrase in sorted(TRANSLATIONS, key=len, reverse=True):
        replacement = TRANSLATIONS[phrase]
        pattern = re.compile(r'(?<!\w)' + re.escape(phrase) + r'(?!\w)', re.I)
        def repl(match):
            return replacement[0].upper() + replacement[1:] if match.group(0)[0].isupper() else replacement
        result = pattern.sub(repl, result)
    return result


def english_draft(de_text: str, version: str, entry_type: str) -> str:
    translated = translate_en(de_text)
    if translated != de_text:
        return translated
    if entry_type == 'fix':
        return f'Faltora {version} fixes issues documented in the changelog.'
    return f'Faltora {version} adds changes documented in the changelog.'


VERSION_MENTION = re.compile(
    r'(?i)(?:ft:version\s*-->\s*|Version\s*(?:\*\*|__)?\s*:?\s*(?:\*\*|__)?\s*)'
    r'(0?[01]\.\d{1,2}(?:\.\d{1,2})?)')


def versions_in_text(text: str) -> set[str]:
    return set(VERSION_MENTION.findall(text))


def version_in_text(version: str, text: str) -> bool:
    return re.search(r'(?<![\d.])' + re.escape(version) + r'(?![\d.])', text) is not None


def source_references(version: str, sources: dict[str, str], version_data: dict) -> str:
    parts = []
    changelog = parse_changelog(sources['docs/CHANGELOG.md'])
    if any(entry['version'] == version for entry in changelog):
        parts.append('Faltora docs/CHANGELOG.md')
    if any(item['version'] == version for item in version_data['history']) or version_data['version'] == version:
        parts.append('Faltora core/version.php')
    if version_in_text(version, sources['docs/PROJECT_STATUS.md']):
        parts.append('Faltora docs/PROJECT_STATUS.md')
    if version_in_text(version, sources['docs/DEVELOPMENT_LOG.md']):
        parts.append('Faltora docs/DEVELOPMENT_LOG.md')
    return '; '.join(parts)


def _section_language(heading: str) -> str:
    heading = heading.strip().lower()
    if 'english' in heading or 'englisch' in heading:
        return 'en'
    if 'deutsch' in heading or 'german' in heading:
        return 'de'
    return 'both'


def _allowed_section(heading: str) -> bool:
    heading = heading.strip().lower()
    if heading in ('deutsch', 'english'):
        return True
    if any(word in heading for word in ('geprüft', 'test', 'bestand', 'doku', 'werkzeug',
                                        'unverändert', 'grenzen', 'offen', 'paket', 'sicherheit')):
        return False
    return any(word in heading for word in ('neu', 'behoben', 'verbessert', 'geändert'))


def _build_entry(version_entry: dict, history: list[dict], sources: dict[str, str],
                 version_data: dict) -> tuple[dict | None, list[str]]:
    version = version_entry['version']
    open_points: list[str] = []
    if version_entry['date'] is None:
        return None, [f'Ungültiges oder fehlendes Datum im Faltora-Changelog für {version}: {version_entry["raw_date"]!r}; nicht erzeugt.']
    title = sanitize_text(TITLE_PREFIX.sub('', version_entry['title']), 120)
    if not title:
        return None, [f'Kein verwertbarer Titel im Faltora-Changelog für {version}; nicht erzeugt.']
    matching_history = [item for item in history if item['version'] == version]
    kind = matching_history[-1]['kind'].lower() if matching_history else ''
    type_text = ' '.join([version_entry['title'], *(section['heading'] for section in version_entry['sections'])])
    if kind == 'fix' or 'fix' in kind or re.search(r'behoben|fehler|nachbesser|feinschliff', type_text, re.I):
        entry_type = 'fix'
    else:
        entry_type = 'feature'
    changes_de = []
    changes_en = []
    english_title = ''
    for section in version_entry['sections']:
        if not _allowed_section(section['heading']):
            continue
        language = _section_language(section['heading'])
        if language == 'en' and section.get('title_en') and not english_title:
            english_title = sanitize_text(section['title_en'], 120)
        for raw_bullet in section['bullets']:
            cleaned = sanitize_text(raw_bullet)
            cleaned = re.sub(r'^(?:Neu|New|Werkzeug|Tooling|Geprüft|Verified|Verbessert|Behoben|'
                             r'Geändert|Improved|Changed|Fixed):\s*', '', cleaned)
            if not cleaned:
                continue
            if language == 'en':
                if cleaned not in changes_en and len(changes_en) < 3:
                    changes_en.append(cleaned)
            elif cleaned not in changes_de and len(changes_de) < 3:
                changes_de.append(cleaned)
        if len(changes_de) >= 3 and (language != 'en' or len(changes_en) >= 3):
            continue
    if not changes_de:
        return None, [f'Keine verwertbaren Änderungen im Faltora-Changelog für {version}; nicht erzeugt.']
    if not changes_en:
        changes_en = [english_draft(text, version, entry_type) for text in changes_de]
    summary_en = english_title or english_draft(title, version, entry_type)
    source_parts = []
    if any(item['version'] == version for item in history) or version_data['version'] == version:
        source_parts.append('Faltora core/version.php')
    source_parts.insert(0, 'Faltora docs/CHANGELOG.md')
    if version_in_text(version, sources['docs/PROJECT_STATUS.md']):
        source_parts.append('Faltora docs/PROJECT_STATUS.md')
    if version_in_text(version, sources['docs/DEVELOPMENT_LOG.md']):
        source_parts.append('Faltora docs/DEVELOPMENT_LOG.md')
    entry = {
        'version': version,
        'date': version_entry['date'],
        'type': entry_type,
        'summary': {'de': title, 'en': summary_en},
        'changes': {'de': changes_de, 'en': changes_en},
        'source': '; '.join(source_parts),
        'reviewed': False,
    }
    return entry, open_points


def _insert_changelog(entries: list[dict], entry: dict) -> list[dict]:
    result = list(entries)
    key = _version_key(entry['version'])
    position = len(result)
    for index, existing in enumerate(result):
        if _version_key(existing['version']) < key:
            position = index
            break
    result.insert(position, entry)
    return result


def _next_package_id(entries: list[dict], entry_date: str) -> str:
    year = entry_date[:4]
    max_number = 0
    for item in entries:
        match = re.fullmatch(r'faltora-(\d{4})-(\d{3})', item.get('packageId', ''))
        if match and match.group(1) == year:
            max_number = max(max_number, int(match.group(2)))
    return f'faltora-{year}-{max_number + 1:03d}'


def _expected_versions_entries(existing_versions: list[dict], changelog_entries: list[dict],
                               history: list[dict], sources: dict[str, str],
                               version_data: dict, open_points: list[str]) -> tuple[list[dict], list[dict]]:
    existing_changelog_versions = {entry['version'] for entry in changelog_entries}
    existing_version_versions = {entry['version'] for entry in existing_versions}
    new_versions = []
    for history_item in history:
        version = history_item['version']
        if version not in existing_changelog_versions and version not in new_versions:
            new_versions.append(version)
    if version_data['version'] and version_data['version'] not in existing_changelog_versions:
        if version_data['version'] not in new_versions:
            new_versions.append(version_data['version'])
    additions = []
    for version in sorted(new_versions, key=_version_key, reverse=True):
        source = source_references(version, sources, version_data)
        additions.append({
            'version': version,
            'type': next((item['kind'] for item in history if item['version'] == version), 'feature'),
            'date': next((item['date'] for item in history if item['version'] == version), ''),
            'packageId': '',
            'summary': '',
            'source': source,
            'reviewed': False,
        })
    return additions, []


def compute_plan(content_dir: str | Path, sources: dict[str, str],
                 source_meta: dict[str, str], release_limit: dict | None = None) -> dict:
    content = Path(content_dir)
    versions_path = content / 'versions.json'
    changelog_path = content / 'changelog.json'
    projects_path = content / 'projects.json'
    seo_path = content / 'seo.json'
    for required in (versions_path, changelog_path, projects_path, seo_path):
        if not required.is_file():
            raise SyncError(f'Portfolio-Inhalte fehlen in {content}: {required.name}')
    try:
        versions_data = json.loads(versions_path.read_text(encoding='utf-8'))
        changelog_data = json.loads(changelog_path.read_text(encoding='utf-8'))
        projects_data = json.loads(projects_path.read_text(encoding='utf-8'))
        seo_data = json.loads(seo_path.read_text(encoding='utf-8'))
    except ValueError as error:
        raise SyncError(f'Portfolio-Inhalte nicht lesbar: {error}') from error
    release = release_limit or load_release_limit()
    limit = release['abgenommen_bis']
    limit_key = _version_key(limit)
    raw_version_data = parse_version_php(sources['core/version.php'])
    raw_source_changelog = parse_changelog(sources['docs/CHANGELOG.md'])
    cut_versions = {item['version'] for item in raw_version_data.get('history', [])
                    if _version_key(item['version']) > limit_key}
    if raw_version_data.get('version') and _version_key(raw_version_data['version']) > limit_key:
        cut_versions.add(raw_version_data['version'])
    cut_versions.update(item['version'] for item in raw_source_changelog
                        if _version_key(item['version']) > limit_key)
    source_above = sorted(cut_versions, key=_version_key, reverse=True)
    if source_above:
        message = (f'Faltora-Quelle enthält Version(en) oberhalb der Freigabegrenze {limit}: '
                   f'{", ".join(source_above)}; abgelehnt.')
        return {
            'changed': {},
            'open_points': [message],
            'new_changelog': [],
            'missing_proof': False,
            'blocking_issue': True,
            'source_above_limit': source_above,
            'source': source_meta,
            'source_versions': len(raw_source_changelog),
            'planned_entries': len(changelog_data.get('entries', [])),
            'release_limit': release,
            'cut_versions': source_above,
        }
    content_versions = [entry.get('version', '') for entry in changelog_data.get('entries', [])]
    content_versions += [entry.get('version', '') for entry in versions_data.get('entries', [])]
    if versions_data.get('startingPoint'):
        content_versions.append(versions_data['startingPoint'])
    newest_content = max((value for value in content_versions if re.fullmatch(r'\d+\.\d+\.\d+', value or '')),
                         key=_version_key, default='')
    source_version = raw_version_data.get('version') or (raw_source_changelog[0]['version'] if raw_source_changelog else '')
    if newest_content and source_version and _version_key(source_version) < _version_key(newest_content):
        message = (f'Faltora-Quelle {source_version} ist älter als der Portfolio-Stand {newest_content} '
                   '(bereits freigegeben); eine Rückstufung wird abgelehnt.')
        return {
            'changed': {},
            'open_points': [message],
            'new_changelog': [],
            'missing_proof': False,
            'blocking_issue': True,
            'source_above_limit': [],
            'source_below_content': [source_version, newest_content],
            'source': source_meta,
            'source_versions': len(raw_source_changelog),
            'planned_entries': len(changelog_data.get('entries', [])),
            'release_limit': release,
            'cut_versions': [],
        }
    version_data = cap_version_data(raw_version_data, limit)
    source_changelog = [item for item in raw_source_changelog
                        if _version_key(item['version']) <= limit_key]
    open_points: list[str] = []

    by_version: dict[str, list[dict]] = {}
    for entry in source_changelog:
        by_version.setdefault(entry['version'], []).append(entry)
    existing_changelog = changelog_data.get('entries', [])
    existing_changelog_versions = {entry['version'] for entry in existing_changelog}
    existing_versions = versions_data.get('entries', [])
    duplicate_new = False
    for version, entries in sorted(by_version.items(), key=lambda item: _version_key(item[0])):
        if len(entries) > 1:
            if version not in existing_changelog_versions:
                duplicate_new = True
            open_points.append(f'Doppelte Version im Faltora-Changelog: {version} ({len(entries)} Einträge); keine Erzeugung aus Doppeleintrag.')

    # Report versions that exist only in history or status text, without a changelog heading.
    history_versions = {item['version'] for item in version_data['history']}
    if version_data['version']:
        history_versions.add(version_data['version'])
    missing_proof = False
    for version in sorted(history_versions, key=_version_key, reverse=True):
        if version not in by_version and version not in existing_changelog_versions:
            missing_proof = True
            open_points.append(f'Kein Changelog-Beleg für Version {version} in core/version.php; nicht erzeugt.')
    for name in ('docs/PROJECT_STATUS.md', 'docs/DEVELOPMENT_LOG.md'):
        for version in sorted(versions_in_text(sources[name]), key=_version_key, reverse=True):
            if _version_key(version) > limit_key:
                cut_versions.add(version)
                continue
            if version not in by_version and version not in existing_changelog_versions:
                open_points.append(f'Version {version} nur als Text in {name} belegt, ohne Changelog-Eintrag; nicht erzeugt.')

    new_changelog_entries = []
    for version, entries in sorted(by_version.items(), key=lambda item: _version_key(item[0]), reverse=True):
        if version in existing_changelog_versions:
            continue
        if len(entries) > 1:
            continue
        entry, points = _build_entry(entries[0], version_data['history'], sources, version_data)
        open_points.extend(points)
        if entry:
            new_changelog_entries.append(entry)

    # Mark legacy editorial entries once, and add proof source if it is missing.
    migrated_changelog = []
    for entry in existing_changelog:
        updated = dict(entry)
        changed = False
        if 'reviewed' not in updated:
            updated['reviewed'] = True
            changed = True
        if not updated.get('source'):
            source = source_references(updated['version'], sources, version_data)
            if not source:
                source = 'Faltora docs/CHANGELOG.md'
            updated['source'] = source
            changed = True
        if updated.get('reviewed') is True:
            # Keep editorial text and news references byte-for-byte.
            for field in ('version', 'date', 'type', 'summary', 'changes', 'news'):
                if field in entry:
                    updated[field] = entry[field]
        migrated_changelog.append(updated)
    planned_changelog_entries = list(migrated_changelog)
    for entry in new_changelog_entries:
        planned_changelog_entries = _insert_changelog(planned_changelog_entries, entry)

    # versions.json: extend the short recent history for new versions; keep existing order.
    planned_versions_entries = []
    for entry in existing_versions:
        updated = dict(entry)
        if 'reviewed' not in updated:
            updated['reviewed'] = True
        planned_versions_entries.append(updated)
    latest_existing = max((entry['version'] for entry in existing_changelog), key=_version_key)
    for entry in reversed(new_changelog_entries):
        if _version_key(entry['version']) <= _version_key(latest_existing):
            continue
        existing_version = next((item for item in planned_versions_entries
                                 if item['version'] == entry['version']), None)
        if existing_version is not None:
            continue
        history_match = next((item for item in version_data['history']
                              if item['version'] == entry['version']), None)
        package_id = _next_package_id(planned_versions_entries, entry['date'])
        planned_versions_entries.insert(0, {
            'version': entry['version'],
            'type': history_match['kind'] if history_match else entry['type'],
            'date': entry['date'],
            'packageId': package_id,
            'summary': entry['summary']['de'],
            'source': entry['source'],
            'reviewed': False,
        })
    # Gaps only for newly added versions beyond the previous latest version.
    all_versions = sorted({entry['version'] for entry in planned_changelog_entries},
                          key=_version_key)
    new_keys = sorted({_version_key(entry['version']) for entry in new_changelog_entries})
    for left, right in zip(all_versions, all_versions[1:]):
        left_key, right_key = _version_key(left), _version_key(right)
        if left_key < _version_key('1.27.0'):
            continue
        expected_next = (left_key[0], left_key[1] + 1, 0)
        if _version_key(right) > expected_next and (_version_key(left) in new_keys or _version_key(right) in new_keys):
            note = f'Zwischenversionen zwischen {left} und {right} sind nicht belegt und werden nicht erfunden.'
            open_points.append(f'Lücke im Faltora-Stand: {left} bis {right}; {note}')
            gaps = versions_data.setdefault('gaps', [])
            if not any(gap.get('from') == left and gap.get('to') == right for gap in gaps):
                gaps.append({'from': left, 'to': right, 'note': note})
    if new_changelog_entries:
        newest = max(planned_changelog_entries, key=lambda entry: _version_key(entry['version']))
        versions_data['startingPoint'] = newest['version']
    versions_data['entries'] = planned_versions_entries

    # projects.json and seo.json: set only sourced Faltora fields. Editorial text,
    # news, screenshots and all other fields stay byte-for-byte untouched.
    target_version = versions_data.get('startingPoint') or version_data.get('version') or ''
    target_entry = next((entry for entry in planned_changelog_entries
                         if entry.get('version') == target_version), None)
    if target_entry is None and planned_changelog_entries:
        target_entry = max(planned_changelog_entries,
                           key=lambda entry: _version_key(entry['version']))
        target_version = target_entry.get('version', target_version)
    target_date = target_entry.get('date', '') if target_entry else ''
    target_anchor = 'v' + target_version.replace('.', '-') if target_version else ''

    faltora_project = next((project for project in projects_data.get('projects', [])
                            if project.get('id') == 'faltora' or project.get('slug') == 'faltora'), None)
    old_project_version = faltora_project.get('version', '') if faltora_project else ''
    old_project_date = faltora_project.get('date', '') if faltora_project else ''
    if faltora_project is not None:
        if target_version:
            faltora_project['version'] = target_version
        if target_date:
            faltora_project['date'] = target_date
            faltora_project['lastModified'] = target_date
    for project in projects_data.get('projects', []):
        for locale in ('de', 'en'):
            status_text = project.get('statusText', {}).get(locale)
            if isinstance(status_text, str):
                project['statusText'][locale] = _replace_faltora_reference(
                    status_text, old_project_version, target_version,
                    old_project_date, target_date)
            for link in project.get('links', {}).get(locale, []):
                if not isinstance(link, dict):
                    continue
                href = link.get('href')
                if isinstance(href, str) and target_anchor:
                    match = re.match(r'^(.*?/(?:en/)?changelog/)#v[\d-]+$', href)
                    if match:
                        link['href'] = match.group(1) + '#' + target_anchor
                if isinstance(link.get('label'), str):
                    link['label'] = _replace_faltora_reference(
                        link['label'], old_project_version, target_version)

    planned_doc_count = len(planned_changelog_entries)
    for key in ('/changelog/', '/en/changelog/'):
        page = seo_data.get('pages', {}).get(key)
        if not isinstance(page, dict):
            continue
        for field in ('title', 'description'):
            if isinstance(page.get(field), str):
                value = _replace_version_tokens(page[field], old_project_version, target_version)
                value = re.sub(r'\b\d+ (Versionen|versions)\b',
                               lambda match, count=planned_doc_count: f'{count} {match.group(1)}', value)
                page[field] = value

    versions_payload = json.dumps(versions_data, ensure_ascii=False, indent=2) + '\n'
    changelog_payload = json.dumps({'schemaVersion': changelog_data.get('schemaVersion', 1),
                                    'entries': planned_changelog_entries},
                                   ensure_ascii=False, indent=2) + '\n'
    projects_payload = json.dumps(projects_data, ensure_ascii=False, indent=2) + '\n'
    seo_payload = json.dumps(seo_data, ensure_ascii=False, indent=2) + '\n'
    changed = {}
    if versions_payload != versions_path.read_text(encoding='utf-8'):
        changed[versions_path] = versions_payload
    if changelog_payload != changelog_path.read_text(encoding='utf-8'):
        changed[changelog_path] = changelog_payload
    if projects_payload != projects_path.read_text(encoding='utf-8'):
        changed[projects_path] = projects_payload
    if seo_payload != seo_path.read_text(encoding='utf-8'):
        changed[seo_path] = seo_payload
    return {
        'changed': changed,
        'open_points': open_points,
        'new_changelog': [entry['version'] for entry in new_changelog_entries],
        'missing_proof': missing_proof,
        'blocking_issue': missing_proof or duplicate_new,
        'source': source_meta,
        'source_versions': len(by_version),
        'planned_entries': len(planned_changelog_entries),
        'release_limit': release,
        'cut_versions': sorted(cut_versions, key=_version_key, reverse=True),
    }


def _write_atomic(path: Path, payload: str) -> None:
    temp = path.with_suffix(path.suffix + '.tmp')
    temp.write_text(payload, encoding='utf-8')
    temp.replace(path)


def run_check(faltora_root: str | Path = DEFAULT_FALTORA, content_dir: str | Path = CONTENT_DIR,
              revision: str | None = None, worktree: bool = False,
              release_file: str | Path | None = None) -> tuple[int, dict]:
    try:
        release = load_release_limit(release_file)
        limit_issues = content_above_limit(content_dir, release['abgenommen_bis'])
        if limit_issues:
            for issue in limit_issues:
                print('FAIL: ' + issue, file=sys.stderr)
            print(f'FEHLER: Portfolio-Inhalte überschreiten die Freigabegrenze {release["abgenommen_bis"]}; nichts geändert.', file=sys.stderr)
            return 1, {'release_limit': release, 'limit_errors': limit_issues,
                       'open_points': limit_issues, 'changed': {}, 'new_changelog': []}
        sources, meta = read_sources(faltora_root, revision=revision, worktree=worktree)
        plan = compute_plan(content_dir, sources, meta, release_limit=release)
    except SyncError as error:
        print(f'FEHLER: {error}', file=sys.stderr)
        return 1, {}
    print(f'Faltora-Quelle: {meta["root"]} ({meta["short"]})')
    print(f'Freigabegrenze: {plan["release_limit"]["abgenommen_bis"]} (Stand {plan["release_limit"]["stand"]})')
    if plan.get('source_above_limit'):
        print(f'FEHLER: Faltora-Quelle enthält Version(en) oberhalb der Freigabegrenze '
              f'{plan["release_limit"]["abgenommen_bis"]}: {", ".join(plan["source_above_limit"])}; abgelehnt.',
              file=sys.stderr)
        return 1, plan
    if plan.get('source_below_content'):
        print(f'FEHLER: Faltora-Quelle {plan["source_below_content"][0]} ist älter als der Portfolio-Stand '
              f'{plan["source_below_content"][1]}; eine Rückstufung wird abgelehnt.', file=sys.stderr)
        return 1, plan
    print(f'Changelog-Versionen in der Quelle: {plan["source_versions"]}; Portfolio-Einträge geplant: {plan["planned_entries"]}')
    if plan['new_changelog']:
        print('Neue Versionen: ' + ', '.join(plan['new_changelog']))
    if plan['open_points']:
        print('Offene Punkte:')
        for point in plan['open_points']:
            print('  - ' + point)
    if plan['changed']:
        print('Unterschiede (Trockenlauf, keine Datei geändert):')
        for path, payload in plan['changed'].items():
            old = path.read_text(encoding='utf-8')
            print(f'  - {path.name}: {len(old.splitlines())} -> {len(payload.splitlines())} Zeilen')
        return 1, plan
    if plan.get('blocking_issue'):
        print('Keine Datei geändert: Pflichtbeleg fehlt oder Doppeleintrag blockiert eine neue Version (siehe offene Punkte).')
        return 1, plan
    print('Keine Unterschiede.')
    return 0, plan


def run_apply(faltora_root: str | Path = DEFAULT_FALTORA, content_dir: str | Path = CONTENT_DIR,
              revision: str | None = None, worktree: bool = False,
              release_file: str | Path | None = None) -> tuple[int, dict]:
    try:
        release = load_release_limit(release_file)
        limit_issues = content_above_limit(content_dir, release['abgenommen_bis'])
        if limit_issues:
            for issue in limit_issues:
                print('FAIL: ' + issue, file=sys.stderr)
            print(f'FEHLER: Portfolio-Inhalte überschreiten die Freigabegrenze {release["abgenommen_bis"]}; nichts geändert.', file=sys.stderr)
            return 1, {'release_limit': release, 'limit_errors': limit_issues,
                       'open_points': limit_issues, 'changed': {}, 'new_changelog': []}
        sources, meta = read_sources(faltora_root, revision=revision, worktree=worktree)
        plan = compute_plan(content_dir, sources, meta, release_limit=release)
    except SyncError as error:
        print(f'FEHLER: {error}', file=sys.stderr)
        return 1, {}
    print(f'Faltora-Quelle: {meta["root"]} ({meta["short"]})')
    print(f'Freigabegrenze: {plan["release_limit"]["abgenommen_bis"]} (Stand {plan["release_limit"]["stand"]})')
    if plan.get('source_above_limit'):
        print(f'FEHLER: Faltora-Quelle enthält Version(en) oberhalb der Freigabegrenze '
              f'{plan["release_limit"]["abgenommen_bis"]}: {", ".join(plan["source_above_limit"])}; abgelehnt.',
              file=sys.stderr)
        return 1, plan
    if plan.get('source_below_content'):
        print(f'FEHLER: Faltora-Quelle {plan["source_below_content"][0]} ist älter als der Portfolio-Stand '
              f'{plan["source_below_content"][1]}; eine Rückstufung wird abgelehnt.', file=sys.stderr)
        return 1, plan
    if plan['new_changelog']:
        print('Neue Versionen: ' + ', '.join(plan['new_changelog']))
    if plan['open_points']:
        print('Offene Punkte:')
        for point in plan['open_points']:
            print('  - ' + point)
    if not plan['changed']:
        print('Keine Änderungen.')
        return 0, plan
    for path, payload in plan['changed'].items():
        _write_atomic(path, payload)
        print(f'Geschrieben: {path}')
    return 0, plan


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--check', action='store_true', help='Nur Unterschiede zeigen (Standard).')
    mode.add_argument('--apply', action='store_true', help='Inhalte schreiben.')
    parser.add_argument('--faltora', default=str(DEFAULT_FALTORA), help='Pfad zum lokalen Faltora-Klon.')
    parser.add_argument('--content-dir', default=str(CONTENT_DIR), help='Pfad zu tools/content.')
    parser.add_argument('--rev', default=None, help='Git-Revision der Faltora-Quelle (Standard: HEAD).')
    parser.add_argument('--worktree', action='store_true', help='Arbeitsstand statt HEAD lesen.')
    parser.add_argument('--freigabe', default=str(RELEASE_FILE), help='Pfad zur Freigabegrenze.')
    args = parser.parse_args(argv)
    if args.apply:
        code, _ = run_apply(args.faltora, args.content_dir, revision=args.rev, worktree=args.worktree,
                            release_file=args.freigabe)
    else:
        code, _ = run_check(args.faltora, args.content_dir, revision=args.rev, worktree=args.worktree,
                            release_file=args.freigabe)
    return code


if __name__ == '__main__':
    raise SystemExit(main())
