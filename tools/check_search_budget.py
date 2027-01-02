#!/usr/bin/env python3
"""Report the search index budget (actual, limit, remaining) and fail on excess."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from site_assets import ROOT
from search_scope import ScopeError, load_scope


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--index', type=Path, default=ROOT / 'assets/search-index.json',
                        help='Pfad zum gebauten Suchindex')
    parser.add_argument('--scope', type=Path, default=None,
                        help='Pfad zur Suchumfang-Konfiguration')
    args = parser.parse_args(argv)
    try:
        scope = load_scope(args.scope)
    except ScopeError as error:
        print(f'FEHLER: {error}', file=sys.stderr)
        return 1
    index = args.index
    if not index.is_file():
        print(f'FEHLER: Suchindex fehlt: {index}', file=sys.stderr)
        return 1
    try:
        payload = json.loads(index.read_text(encoding='utf-8'))
    except (OSError, ValueError) as error:
        print(f'FEHLER: Suchindex nicht lesbar: {error}', file=sys.stderr)
        return 1
    entries = payload.get('entries')
    if not isinstance(entries, list):
        print('FEHLER: Suchindex enthält keine Eintragsliste.', file=sys.stderr)
        return 1
    limit = scope['budgetBytes']
    size = index.stat().st_size
    rest = limit - size
    print(f"Suchbudget: Ist {size} Bytes, Grenze {limit} Bytes, Rest {rest} Bytes, Einträge {len(entries)}.")
    if size > limit:
        print(f'FEHLER: Suchbudget überschritten um {-rest} Bytes: Ist {size} > Grenze {limit}.', file=sys.stderr)
        return 1
    print('PASS: Suchbudget eingehalten.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
