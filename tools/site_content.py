#!/usr/bin/env python3
"""Load and validate the central portfolio content in tools/content/.

Every file is validated against required fields. A missing or invalid value is
an error with a non-zero exit code; there are no silent fallback values.
"""
from __future__ import annotations

from datetime import date
from html import escape
import json
from pathlib import Path
import re
import sys

from site_assets import ROOT

CONTENT = ROOT / 'tools/content'
FILES = ('versions.json', 'statistics.json', 'features.json', 'news.json',
         'changelog.json', 'milestones.json', 'roadmap.json',
         'portfolio-version.json', 'portfolio-history.json', 'projects.json', 'seo.json')
SEMVER = re.compile(r'^\d+\.\d+\.\d+$')
PORTFOLIO_VERSION = re.compile(r'^\d+\.\d{2}\.0$')
PACKAGE_ID = re.compile(r'^faltora-\d{4}-\d{3}$')
PORTFOLIO_PACKAGE = re.compile(r'^P-AW\d{2}$')
NEWS_ID = re.compile(r'^[a-z0-9]+(?:-[a-z0-9]+)*$')
NEWS_CATEGORIES = ('Faltora', 'Portfolio', 'Infrastruktur')
REQUIRED_STATISTICS = ('templates', 'industries', 'colorStyles', 'designFamilies', 'modules', 'languages')


class ContentError(ValueError):
    """Raised when a content file is missing, malformed or incomplete."""


def _fail(file: str, message: str):
    raise ContentError(f'{file}: {message}')


def _text(value, file: str, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        _fail(file, f'required field "{field}" is missing or empty')
    return value.strip()


def _iso_date(value, file: str, field: str) -> str:
    _text(value, file, field)
    try:
        date.fromisoformat(value)
    except ValueError:
        _fail(file, f'field "{field}" is not an ISO date: {value!r}')
    return value


def _load(file: str) -> dict:
    path = CONTENT / file
    if not path.is_file():
        _fail(file, f'missing content file at {path}')
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except ValueError as error:
        _fail(file, f'invalid JSON: {error}')
    if not isinstance(data, dict):
        _fail(file, 'top level must be a JSON object')
    if data.get('schemaVersion') != 1:
        _fail(file, 'schemaVersion must be 1')
    return data


def load_versions() -> dict:
    file = 'versions.json'
    data = _load(file)
    starting = _text(data.get('startingPoint'), file, 'startingPoint')
    history_from = _text(data.get('historyFrom'), file, 'historyFrom')
    for field, value in (('startingPoint', starting), ('historyFrom', history_from)):
        if not SEMVER.fullmatch(value):
            _fail(file, f'{field} is not a semantic version: {value!r}')
    entries = data.get('entries')
    if not isinstance(entries, list) or not entries:
        _fail(file, 'entries must be a non-empty list')
    seen_ids = set()
    versions = set()
    for index, entry in enumerate(entries):
        if not isinstance(entry, dict):
            _fail(file, f'entries[{index}] must be an object')
        version = _text(entry.get('version'), file, f'entries[{index}].version')
        if not SEMVER.fullmatch(version):
            _fail(file, f'entries[{index}].version is not a semantic version: {version!r}')
        _text(entry.get('type'), file, f'entries[{index}].type')
        _iso_date(entry.get('date'), file, f'entries[{index}].date')
        package_id = _text(entry.get('packageId'), file, f'entries[{index}].packageId')
        if not PACKAGE_ID.fullmatch(package_id):
            _fail(file, f'entries[{index}].packageId must look like faltora-<YYYY>-<NNN>: {package_id!r}')
        if package_id in seen_ids:
            _fail(file, f'duplicate packageId: {package_id}')
        seen_ids.add(package_id)
        _text(entry.get('summary'), file, f'entries[{index}].summary')
        _text(entry.get('source'), file, f'entries[{index}].source')
        versions.add(version)
    if starting not in versions:
        _fail(file, f'startingPoint {starting} has no entry')
    if history_from not in versions:
        _fail(file, f'historyFrom {history_from} has no entry')
    gaps = data.get('gaps')
    if not isinstance(gaps, list):
        _fail(file, 'gaps must be a list')
    for index, gap in enumerate(gaps):
        if not isinstance(gap, dict):
            _fail(file, f'gaps[{index}] must be an object')
        _text(gap.get('from'), file, f'gaps[{index}].from')
        _text(gap.get('to'), file, f'gaps[{index}].to')
        _text(gap.get('note'), file, f'gaps[{index}].note')
    return data


def load_statistics() -> dict:
    file = 'statistics.json'
    data = _load(file)
    _text(data.get('confirmedBy'), file, 'confirmedBy')
    statistics = data.get('statistics')
    if not isinstance(statistics, list) or not statistics:
        _fail(file, 'statistics must be a non-empty list')
    keys = []
    for index, item in enumerate(statistics):
        if not isinstance(item, dict):
            _fail(file, f'statistics[{index}] must be an object')
        key = _text(item.get('key'), file, f'statistics[{index}].key')
        value = item.get('value')
        if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
            _fail(file, f'statistics[{index}].value must be a positive integer')
        _text(item.get('de'), file, f'statistics[{index}].de')
        _text(item.get('en'), file, f'statistics[{index}].en')
        if key in keys:
            _fail(file, f'duplicate statistic key: {key}')
        keys.append(key)
    missing = [key for key in REQUIRED_STATISTICS if key not in keys]
    if missing:
        _fail(file, 'missing required statistics: ' + ', '.join(missing))
    return data


def load_features() -> dict:
    file = 'features.json'
    data = _load(file)
    stats = {item['key'] for item in load_statistics()['statistics']}
    features = data.get('features')
    if not isinstance(features, list) or not features:
        _fail(file, 'features must be a non-empty list')
    seen = set()
    for index, item in enumerate(features):
        if not isinstance(item, dict):
            _fail(file, f'features[{index}] must be an object')
        key = _text(item.get('key'), file, f'features[{index}].key')
        if key in seen:
            _fail(file, f'duplicate feature key: {key}')
        seen.add(key)
        _text(item.get('de'), file, f'features[{index}].de')
        _text(item.get('en'), file, f'features[{index}].en')
        refs = item.get('statistics')
        if not isinstance(refs, list):
            _fail(file, f'features[{index}].statistics must be a list')
        for ref in refs:
            if ref not in stats:
                _fail(file, f'features[{index}] references unknown statistic: {ref!r}')
    return data


def load_portfolio_version() -> dict:
    file = 'portfolio-version.json'
    data = _load(file)
    version = _text(data.get('version'), file, 'version')
    if not PORTFOLIO_VERSION.fullmatch(version):
        _fail(file, f'version must look like 1.01.0: {version!r}')
    history = data.get('history')
    if not isinstance(history, list) or not history:
        _fail(file, 'history must be a non-empty list')
    seen_versions = set()
    seen_packages = set()
    for index, entry in enumerate(history):
        if not isinstance(entry, dict):
            _fail(file, f'history[{index}] must be an object')
        entry_version = _text(entry.get('version'), file, f'history[{index}].version')
        if not PORTFOLIO_VERSION.fullmatch(entry_version):
            _fail(file, f'history[{index}].version must look like 1.01.0: {entry_version!r}')
        if entry_version in seen_versions:
            _fail(file, f'duplicate portfolio version: {entry_version}')
        seen_versions.add(entry_version)
        package = _text(entry.get('package'), file, f'history[{index}].package')
        if not PORTFOLIO_PACKAGE.fullmatch(package):
            _fail(file, f'history[{index}].package must look like P-AW04: {package!r}')
        if package in seen_packages:
            _fail(file, f'duplicate portfolio package: {package}')
        seen_packages.add(package)
        _iso_date(entry.get('date'), file, f'history[{index}].date')
        _text(entry.get('summary'), file, f'history[{index}].summary')
        benefit = entry.get('benefit')
        if not isinstance(benefit, dict):
            _fail(file, f'history[{index}].benefit must be an object')
        for locale in ('de', 'en'):
            _text(benefit.get(locale), file, f'history[{index}].benefit.{locale}')
    if history[-1]['version'] != version:
        _fail(file, 'version must equal the last history entry')
    return data


def load_portfolio_history() -> dict:
    file = 'portfolio-history.json'
    data = _load(file)
    if data.get('published') is not False:
        _fail(file, 'published must be false; the portfolio history is internal')
    _text(data.get('note'), file, 'note')
    entries = data.get('entries')
    if not isinstance(entries, list) or not entries:
        _fail(file, 'entries must be a non-empty list')
    seen_versions = set()
    previous_key = None
    for index, entry in enumerate(entries):
        if not isinstance(entry, dict):
            _fail(file, f'entries[{index}] must be an object')
        version = _text(entry.get('version'), file, f'entries[{index}].version')
        if not PORTFOLIO_VERSION.fullmatch(version):
            _fail(file, f'entries[{index}].version must look like 1.01.0: {version!r}')
        if version in seen_versions:
            _fail(file, f'duplicate archived portfolio version: {version}')
        seen_versions.add(version)
        key = tuple(int(part) for part in version.split('.'))
        if previous_key is not None and key <= previous_key:
            _fail(file, f'entries must be sorted from oldest to newest: {version}')
        previous_key = key
        package = _text(entry.get('package'), file, f'entries[{index}].package')
        if not PORTFOLIO_PACKAGE.fullmatch(package):
            _fail(file, f'entries[{index}].package must look like P-AW04: {package!r}')
        _iso_date(entry.get('date'), file, f'entries[{index}].date')
        _text(entry.get('summary'), file, f'entries[{index}].summary')
        benefit = entry.get('benefit')
        if not isinstance(benefit, dict):
            _fail(file, f'entries[{index}].benefit must be an object')
        for locale in ('de', 'en'):
            _text(benefit.get(locale), file, f'entries[{index}].benefit.{locale}')
    return data


def load_seo() -> dict:
    file = 'seo.json'
    data = _load(file)
    pages = data.get('pages')
    if not isinstance(pages, dict) or not pages:
        _fail(file, 'pages must be a non-empty object')
    titles = set()
    descriptions = set()
    for path, metadata in pages.items():
        if not isinstance(path, str) or not path.startswith('/'):
            _fail(file, f'page path must start with /: {path!r}')
        if not isinstance(metadata, dict):
            _fail(file, f'pages[{path!r}] must be an object')
        title = _text(metadata.get('title'), file, f'pages[{path!r}].title')
        description = _text(metadata.get('description'), file, f'pages[{path!r}].description')
        if not 50 <= len(title) <= 60:
            _fail(file, f'pages[{path!r}].title must have 50 to 60 characters: {len(title)}')
        if not 140 <= len(description) <= 160:
            _fail(file, f'pages[{path!r}].description must have 140 to 160 characters: {len(description)}')
        if title in titles:
            _fail(file, f'duplicate title: {title!r}')
        if description in descriptions:
            _fail(file, f'duplicate description: {description!r}')
        titles.add(title)
        descriptions.add(description)
    return data


def seo_for(path: str) -> dict:
    pages = load_seo()['pages']
    if path not in pages:
        _fail('seo.json', f'no metadata for page path {path!r}')
    return pages[path]


def load_news() -> dict:
    file = 'news.json'
    data = _load(file)
    categories = data.get('categories')
    if not isinstance(categories, list) or not categories:
        _fail(file, 'categories must be a non-empty list')
    if tuple(categories) != NEWS_CATEGORIES:
        _fail(file, f'categories must be {list(NEWS_CATEGORIES)!r}')
    entries = data.get('entries')
    if not isinstance(entries, list) or not entries:
        _fail(file, 'entries must be a non-empty list')
    seen = set()
    for index, entry in enumerate(entries):
        if not isinstance(entry, dict):
            _fail(file, f'entries[{index}] must be an object')
        news_id = _text(entry.get('id'), file, f'entries[{index}].id')
        if not NEWS_ID.fullmatch(news_id):
            _fail(file, f'entries[{index}].id is invalid: {news_id!r}')
        if news_id in seen:
            _fail(file, f'duplicate news id: {news_id}')
        seen.add(news_id)
        _iso_date(entry.get('date'), file, f'entries[{index}].date')
        _text(entry.get('project'), file, f'entries[{index}].project')
        category = _text(entry.get('category'), file, f'entries[{index}].category')
        if category not in categories:
            _fail(file, f'entries[{index}].category is not listed in categories: {category!r}')
        if entry.get('version') is not None:
            version = _text(entry.get('version'), file, f'entries[{index}].version')
            if not SEMVER.fullmatch(version):
                _fail(file, f'entries[{index}].version is not a semantic version: {version!r}')
        image = entry.get('image')
        if image is not None:
            if not isinstance(image, dict):
                _fail(file, f'entries[{index}].image must be an object or null')
            alt = image.get('alt')
            if not isinstance(alt, dict):
                _fail(file, f'entries[{index}].image.alt must be an object')
            for locale in ('de', 'en'):
                source = _text(image.get(locale), file, f'entries[{index}].image.{locale}')
                if not source.startswith('/assets/') or '..' in source:
                    _fail(file, f'entries[{index}].image.{locale} must point to /assets/')
                if not (ROOT / source.lstrip('/')).is_file():
                    _fail(file, f'entries[{index}].image.{locale} does not exist: {source}')
                _text(alt.get(locale), file, f'entries[{index}].image.alt.{locale}')
        for locale in ('de', 'en'):
            content = entry.get(locale)
            if not isinstance(content, dict):
                _fail(file, f'entries[{index}].{locale} must be an object')
            _text(content.get('title'), file, f'entries[{index}].{locale}.title')
            _text(content.get('summary'), file, f'entries[{index}].{locale}.summary')
            body = content.get('body')
            if not isinstance(body, list) or not body:
                _fail(file, f'entries[{index}].{locale}.body must be a non-empty list')
            for p_index, paragraph in enumerate(body):
                _text(paragraph, file, f'entries[{index}].{locale}.body[{p_index}]')
    return data


def load_changelog() -> dict:
    file = 'changelog.json'
    changelog_version = re.compile(r'^\d+\.\d+(?:\.\d+)?$')
    data = _load(file)
    entries = data.get('entries')
    if not isinstance(entries, list) or not entries:
        _fail(file, 'entries must be a non-empty list')
    seen = set()
    news_ids = {entry['id'] for entry in load_news()['entries']}
    previous_key = None
    for index, entry in enumerate(entries):
        if not isinstance(entry, dict):
            _fail(file, f'entries[{index}] must be an object')
        version = _text(entry.get('version'), file, f'entries[{index}].version')
        if not changelog_version.fullmatch(version):
            _fail(file, f'entries[{index}].version is not a valid version')
        if version in seen:
            _fail(file, f'duplicate changelog version: {version}')
        seen.add(version)
        key = tuple(int(part) for part in version.split('.'))
        key = key + (0,) * (3 - len(key))
        if previous_key is not None and key >= previous_key:
            _fail(file, f'entries must be sorted from newest to oldest: {version}')
        previous_key = key
        _iso_date(entry.get('date'), file, f'entries[{index}].date')
        _text(entry.get('source'), file, f'entries[{index}].source')
        if not isinstance(entry.get('reviewed'), bool):
            _fail(file, f'entries[{index}].reviewed must be a boolean')
        entry_type = _text(entry.get('type'), file, f'entries[{index}].type')
        if entry_type not in ('feature', 'fix'):
            _fail(file, f'entries[{index}].type must be feature or fix: {entry_type!r}')
        summary = entry.get('summary')
        changes = entry.get('changes')
        if not isinstance(summary, dict) or not isinstance(changes, dict):
            _fail(file, f'entries[{index}] needs summary and changes objects')
        for locale in ('de', 'en'):
            _text(summary.get(locale), file, f'entries[{index}].summary.{locale}')
            items = changes.get(locale)
            if not isinstance(items, list) or not items:
                _fail(file, f'entries[{index}].changes.{locale} must be a non-empty list')
            for c_index, item in enumerate(items):
                _text(item, file, f'entries[{index}].changes.{locale}[{c_index}]')
        news = entry.get('news', [])
        if not isinstance(news, list):
            _fail(file, f'entries[{index}].news must be a list')
        for news_id in news:
            if news_id not in news_ids:
                _fail(file, f'entries[{index}].news references unknown news id: {news_id!r}')
    return data


def load_milestones() -> dict:
    file = 'milestones.json'
    data = _load(file)
    milestones = data.get('milestones')
    if not isinstance(milestones, list) or not milestones:
        _fail(file, 'milestones must be a non-empty list')
    for index, item in enumerate(milestones):
        if not isinstance(item, dict):
            _fail(file, f'milestones[{index}] must be an object')
        _text(item.get('date'), file, f'milestones[{index}].date')
        _text(item.get('de'), file, f'milestones[{index}].de')
        _text(item.get('en'), file, f'milestones[{index}].en')
    return data


def load_roadmap() -> dict:
    file = 'roadmap.json'
    data = _load(file)
    items = data.get('items')
    if not isinstance(items, list) or not items:
        _fail(file, 'items must be a non-empty list')
    seen = set()
    for index, item in enumerate(items):
        if not isinstance(item, dict):
            _fail(file, f'items[{index}] must be an object')
        key = _text(item.get('key'), file, f'items[{index}].key')
        if key in seen:
            _fail(file, f'duplicate roadmap key: {key}')
        seen.add(key)
        _text(item.get('status'), file, f'items[{index}].status')
        _text(item.get('de'), file, f'items[{index}].de')
        _text(item.get('en'), file, f'items[{index}].en')
    return data


def load_projects() -> dict:
    file = 'projects.json'
    data = _load(file)
    projects = data.get('projects')
    if not isinstance(projects, list) or not projects:
        _fail(file, 'projects must be a non-empty list')
    seen_ids = set()
    seen_slugs = set()
    allowed_status = {'active', 'paused', 'in-progress'}
    for index, project in enumerate(projects):
        if not isinstance(project, dict):
            _fail(file, f'projects[{index}] must be an object')
        project_id = _text(project.get('id'), file, f'projects[{index}].id')
        slug = _text(project.get('slug'), file, f'projects[{index}].slug')
        if not NEWS_ID.fullmatch(slug):
            _fail(file, f'projects[{index}].slug is invalid: {slug!r}')
        if project_id in seen_ids or slug in seen_slugs:
            _fail(file, f'duplicate project id or slug: {project_id!r}/{slug!r}')
        seen_ids.add(project_id)
        seen_slugs.add(slug)
        _text(project.get('name'), file, f'projects[{index}].name')
        status = _text(project.get('status'), file, f'projects[{index}].status')
        if status not in allowed_status:
            _fail(file, f'projects[{index}].status is invalid: {status!r}')
        _text(project.get('version'), file, f'projects[{index}].version')
        _iso_date(project.get('date'), file, f'projects[{index}].date')
        _iso_date(project.get('lastModified'), file, f'projects[{index}].lastModified')
        for field in ('image', 'imageAlt', 'summary', 'what', 'users', 'statusText', 'tech',
                      'links', 'sourceNote', 'gallery', 'capabilities'):
            if field not in project:
                _fail(file, f'projects[{index}] missing field {field}')
        for locale in ('de', 'en'):
            source = _text(project['image'].get(locale), file, f'projects[{index}].image.{locale}')
            if not source.startswith('/assets/') or '..' in source:
                _fail(file, f'projects[{index}].image.{locale} must point to /assets/')
            if not (ROOT / source.lstrip('/')).is_file():
                _fail(file, f'projects[{index}].image.{locale} does not exist: {source}')
            _text(project['imageAlt'].get(locale), file, f'projects[{index}].imageAlt.{locale}')
            for field in ('summary', 'what', 'users', 'statusText', 'tech', 'sourceNote'):
                _text(project[field].get(locale), file, f'projects[{index}].{field}.{locale}')
            capabilities = project['capabilities'].get(locale)
            if not isinstance(capabilities, list) or not capabilities:
                _fail(file, f'projects[{index}].capabilities.{locale} must be a non-empty list')
            for c_index, item in enumerate(capabilities):
                _text(item, file, f'projects[{index}].capabilities.{locale}[{c_index}]')
            links = project['links'].get(locale)
            if not isinstance(links, list) or not links:
                _fail(file, f'projects[{index}].links.{locale} must be a non-empty list')
            for l_index, item in enumerate(links):
                if not isinstance(item, dict):
                    _fail(file, f'projects[{index}].links.{locale}[{l_index}] must be an object')
                _text(item.get('label'), file, f'projects[{index}].links.{locale}[{l_index}].label')
                _text(item.get('href'), file, f'projects[{index}].links.{locale}[{l_index}].href')
            gallery = project['gallery'].get(locale)
            if not isinstance(gallery, list):
                _fail(file, f'projects[{index}].gallery.{locale} must be a list')
            for g_index, item in enumerate(gallery):
                if not isinstance(item, dict):
                    _fail(file, f'projects[{index}].gallery.{locale}[{g_index}] must be an object')
                source = _text(item.get('src'), file, f'projects[{index}].gallery.{locale}[{g_index}].src')
                if not source.startswith('/assets/') or '..' in source or not (ROOT / source.lstrip('/')).is_file():
                    _fail(file, f'projects[{index}].gallery.{locale}[{g_index}].src does not exist: {source}')
                _text(item.get('alt'), file, f'projects[{index}].gallery.{locale}[{g_index}].alt')
                _text(item.get('caption'), file, f'projects[{index}].gallery.{locale}[{g_index}].caption')
    return data


def load_all() -> dict:
    return {
        'versions': load_versions(),
        'statistics': load_statistics(),
        'features': load_features(),
        'news': load_news(),
        'changelog': load_changelog(),
        'milestones': load_milestones(),
        'roadmap': load_roadmap(),
        'portfolioVersion': load_portfolio_version(),
        'portfolioHistory': load_portfolio_history(),
        'projects': load_projects(),
        'seo': load_seo(),
    }


def sorted_news() -> list[dict]:
    """Return news newest first; equal dates keep the documented file order."""
    return sorted(load_news()['entries'], key=lambda entry: entry['date'], reverse=True)


def statistics_for(locale: str) -> list[dict]:
    if locale not in ('de', 'en'):
        raise ContentError(f'unsupported locale: {locale}')
    return load_statistics()['statistics']


def stats_bar(locale: str) -> str:
    items = []
    for item in statistics_for(locale):
        items.append(f'<span><b>{item["value"]}</b> {escape(item[locale])}</span>')
    return '<div class="studio-stats">' + ''.join(items) + '</div>'


def feature_list(locale: str) -> list[str]:
    return [f'{item["value"]} {item[locale]}' for item in statistics_for(locale)]


def news_url(news_id: str, locale: str) -> str:
    base = '/neuigkeiten/' if locale == 'de' else '/en/news/'
    return f'{base}{news_id}/'


def archive_url(locale: str) -> str:
    return '/neuigkeiten/' if locale == 'de' else '/en/news/'


def timeline_url(locale: str) -> str:
    return '/neuigkeiten/verlauf/' if locale == 'de' else '/en/news/timeline/'


def feed_url(locale: str) -> str:
    return '/neuigkeiten/feed.xml' if locale == 'de' else '/en/news/feed.xml'


def feed_preview_url(locale: str) -> str:
    return '/neuigkeiten/feed/' if locale == 'de' else '/en/news/feed/'


def portfolio_version() -> str:
    return load_portfolio_version()['version']


def changelog_url(locale: str) -> str:
    return '/changelog/' if locale == 'de' else '/en/changelog/'


def changelog_feed_url(locale: str) -> str:
    return changelog_url(locale) + 'changelog.xml'


def changelog_feed_preview_url(locale: str) -> str:
    return changelog_url(locale) + 'feed/'


def changelog_anchor(version: str) -> str:
    return 'v' + version.replace('.', '-')


def changelog_latest_version() -> str:
    return load_changelog()['entries'][0]['version']


def changelog_current_url(locale: str) -> str:
    return changelog_url(locale) + '#' + changelog_anchor(changelog_latest_version())


def main() -> int:
    try:
        content = load_all()
    except ContentError as error:
        print(f'FEHLER: {error}', file=sys.stderr)
        return 1
    print('Inhalte gültig: ' + ', '.join(FILES) + f' ({len(content["news"]["entries"])} Meldungen, '
          f'{len(content["versions"]["entries"])} Versionseinträge, '
          f'{len(content["changelog"]["entries"])} Changelog-Einträge, '
          f'Portfolio {content["portfolioVersion"]["version"]})')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
