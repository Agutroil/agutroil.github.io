#!/usr/bin/env python3
"""Bump the portfolio version by one minor step (+0.01) for a completed package.

The default is a dry run: nothing is written. Use --apply to write the new
entry. Double protection: a package ID can only be recorded once, and the
computed version must not already exist in the history.
"""
from __future__ import annotations

import argparse
from datetime import date
import json
from pathlib import Path
import sys

from site_assets import ROOT
from site_content import (ContentError, PORTFOLIO_PACKAGE, _fail, _iso_date,
                          _text, load_portfolio_version)

VERSION_FILE = ROOT / 'tools/content/portfolio-version.json'


def next_version(current: str) -> str:
    major, minor, patch = (int(part) for part in current.split('.'))
    if patch != 0:
        raise ContentError(f'portfolio version must end in .0: {current}')
    return f'{major}.{minor + 1:02d}.0'


def bump_data(data: dict, package: str, summary: str, entry_date: str,
              file: str = 'portfolio-version.json', benefit_de: str = '',
              benefit_en: str = '') -> dict:
    _text(package, file, 'package')
    if not PORTFOLIO_PACKAGE.fullmatch(package):
        _fail(file, f'package must look like P-AW05: {package!r}')
    _text(summary, file, 'summary')
    _text(benefit_de, file, 'benefit.de')
    _text(benefit_en, file, 'benefit.en')
    _iso_date(entry_date, file, 'date')
    history = data.get('history')
    if not isinstance(history, list) or not history:
        _fail(file, 'history must be a non-empty list')
    if any(entry.get('package') == package for entry in history):
        _fail(file, f'package {package} is already recorded (double-bump protection)')
    new_version = next_version(data['version'])
    if any(entry.get('version') == new_version for entry in history) or new_version == data['version']:
        _fail(file, f'version {new_version} already exists (double-bump protection)')
    updated = json.loads(json.dumps(data))
    updated['version'] = new_version
    updated['history'].append({'version': new_version, 'package': package,
                               'date': entry_date, 'summary': summary.strip(),
                               'benefit': {'de': benefit_de.strip(), 'en': benefit_en.strip()}})
    return updated


def write_version_file(updated: dict, path: Path | None = None) -> None:
    path = path or VERSION_FILE
    payload = json.dumps(updated, ensure_ascii=False, indent=2) + '\n'
    temp = path.with_suffix(path.suffix + '.tmp')
    temp.write_text(payload, encoding='utf-8')
    temp.replace(path)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--package', required=True, help='package ID, for example P-AW05')
    parser.add_argument('--summary', required=True, help='short description of the package')
    parser.add_argument('--benefit-de', required=True, help='German benefit for the changelog')
    parser.add_argument('--benefit-en', required=True, help='English benefit for the changelog')
    parser.add_argument('--date', default=date.today().isoformat(), help='ISO date (default: today)')
    parser.add_argument('--apply', action='store_true', help='write the new entry (default: dry run)')
    parser.add_argument('--dry-run', action='store_true', help='explicit dry run; does not write')
    args = parser.parse_args(argv)
    if args.apply and args.dry_run:
        print('FEHLER: --apply und --dry-run schließen sich aus', file=sys.stderr)
        return 2
    try:
        current = load_portfolio_version()
        updated = bump_data(current, args.package, args.summary, args.date,
                            benefit_de=args.benefit_de, benefit_en=args.benefit_en)
    except ContentError as error:
        print(f'FEHLER: {error}', file=sys.stderr)
        return 1
    new_version = updated['version']
    print(f'Portfolio {current["version"]} -> {new_version} ({args.package}, {args.date})')
    if not args.apply:
        print('Trockenlauf: keine Datei geändert. Mit --apply schreiben.')
        return 0
    write_version_file(updated)
    try:
        display = VERSION_FILE.relative_to(ROOT)
    except ValueError:
        display = VERSION_FILE
    print(f'Geschrieben: {display}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
