#!/usr/bin/env python3
"""Fail on hard-coded portfolio version literals in maintained files.

The central source tools/content/portfolio-version.json is the only place for a
portfolio version. Clear exceptions: documented product/changelog history,
test files and fixtures, and measurement artifacts. Generated
assets/search-index.json is validated against the central source instead of
being searched for literals.
"""
from __future__ import annotations

import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
VERSION_FILE = ROOT / 'tools/content/portfolio-version.json'
SEARCH_INDEX = ROOT / 'assets/search-index.json'

TEXT_SUFFIXES = {
    '.md', '.markdown', '.html', '.htm', '.py', '.sh', '.json', '.yml', '.yaml',
    '.txt', '.js', '.mjs', '.cjs', '.css', '.xml', '.toml', '.ini', '.cfg',
}

# Central source and documented Faltora/product history stay untouched.
HISTORY_EXCEPTIONS = {
    'tools/content/portfolio-version.json',
    'tools/content/portfolio-history.json',
    'tools/content/changelog.json',
    'tools/content/versions.json',
    'changelog/index.html',
    'en/changelog/index.html',
    'changelog/changelog.xml',
    'en/changelog/changelog.xml',
}
HISTORY_GLOBS = ('tools/testdata/**',)
TEST_FILE = re.compile(r'(^|/)(?:test_[^/]*\.py|tests?/.*|.*\.test\.(?:js|ts))$')
MEASUREMENT_ARTIFACT = re.compile(
    r'(^|/)(?:.*(?:messwerte|messung|measurement|performance-report|search-report)[^/]*'
    r'\.(?:json|html))$', re.I)
GENERATED_INDEX = 'assets/search-index.json'

PORTFOLIO_LITERAL_PATTERNS = (
    re.compile(r'(?i)\bportfolio\s+1\.\d{2}\.0\b'),
    re.compile(r'(?i)\bportfolio[-\s]+(?:version|versions?|stand)\s*[:=]?\s*["\']?1\.\d{2}\.0\b'),
    re.compile(r'(?i)\bportfolio[_-]?version\b\s*[:=]?\s*["\']?1\.\d{2}\.0\b'),
    re.compile(r'(?i)\bportfolio[_-]?version\s+1\.\d{2}\.0\b'),
    re.compile(r'(?i)\b1\.\d{2}\.0\b\s+des\s+portfolios\b'),
)


def _central_version() -> str:
    try:
        data = json.loads(VERSION_FILE.read_text(encoding='utf-8'))
        version = data.get('version')
    except (OSError, ValueError):
        return ''
    return version if isinstance(version, str) else ''


def _files() -> list[Path]:
    try:
        names = subprocess.check_output(
            ['git', 'ls-files', '--cached', '--others', '--exclude-standard'],
            cwd=ROOT, text=True).splitlines()
    except (OSError, subprocess.CalledProcessError):
        names = [str(path.relative_to(ROOT)) for path in ROOT.rglob('*') if path.is_file()]
    files = []
    for name in sorted(set(names)):
        path = ROOT / name
        if not path.is_file() or path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        relative = path.relative_to(ROOT).as_posix()
        if any(part in {'.git', 'node_modules', '__pycache__', 'venv', '.venv'}
               for part in Path(relative).parts):
            continue
        if relative in HISTORY_EXCEPTIONS or relative == GENERATED_INDEX:
            continue
        if any(Path(relative).match(pattern) for pattern in HISTORY_GLOBS):
            continue
        if TEST_FILE.search(relative) or MEASUREMENT_ARTIFACT.search(relative):
            continue
        files.append((path, relative))
    return files


def run_checks() -> list[str]:
    errors: list[str] = []
    current = _central_version()
    if not current:
        errors.append('tools/content/portfolio-version.json: central portfolio version missing or invalid')

    if SEARCH_INDEX.is_file():
        try:
            payload = json.loads(SEARCH_INDEX.read_text(encoding='utf-8'))
        except (OSError, ValueError) as exc:
            errors.append(f'{GENERATED_INDEX}: generated index not readable: {exc}')
        else:
            if payload.get('portfolioVersion') != current:
                errors.append(
                    f'{GENERATED_INDEX}: portfolioVersion {payload.get("portfolioVersion")!r} '
                    f'!= central {current!r}')

    for path, relative in _files():
        try:
            text = path.read_text(encoding='utf-8', errors='ignore')
        except OSError as exc:
            errors.append(f'{relative}: not readable: {exc}')
            continue
        for number, line in enumerate(text.splitlines(), 1):
            for pattern in PORTFOLIO_LITERAL_PATTERNS:
                if pattern.search(line):
                    errors.append(f'{relative}:{number}: hard-coded portfolio version literal: {line.strip()[:140]}')
                    break
    return errors


def main() -> int:
    errors = run_checks()
    if errors:
        for error in errors:
            print('FAIL:', error)
        return 1
    print('PASS: no hard-coded portfolio version literals outside the clear exceptions.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
