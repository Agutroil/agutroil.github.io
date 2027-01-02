#!/usr/bin/env python3
"""Load and validate the public search scope and its size budget.

The configuration file tools/content/search-scope.json is the single place that
lists public page groups and every documentation file with a reason. Internal
documents stay listed with "include": false and a reason; they are not hidden in
code. All docs/*.md files and README.md must be listed so new documents cannot
enter the public search index by accident.
"""
from __future__ import annotations

import json
from pathlib import Path

from site_assets import ROOT

SCOPE_FILE = ROOT / 'tools/content/search-scope.json'


class ScopeError(ValueError):
    """Raised when the search scope configuration is missing or invalid."""


def _reason(entry: dict, file: Path, index: int, kind: str) -> None:
    reason = entry.get('reason')
    if not isinstance(reason, str) or not reason.strip():
        raise ScopeError(f'{file}: {kind}[{index}] braucht eine kurze Begründung in "reason"')


def load_scope(path: str | Path | None = None) -> dict:
    file = Path(path) if path is not None else SCOPE_FILE
    if not file.is_file():
        raise ScopeError(f'Suchumfang-Konfiguration fehlt: {file}')
    try:
        data = json.loads(file.read_text(encoding='utf-8'))
    except (OSError, ValueError) as error:
        raise ScopeError(f'Suchumfang-Konfiguration nicht lesbar: {error}') from error
    if not isinstance(data, dict) or data.get('schemaVersion') != 1:
        raise ScopeError(f'{file}: schemaVersion muss 1 sein')
    budget = data.get('budgetBytes')
    if not isinstance(budget, int) or isinstance(budget, bool) or budget <= 0:
        raise ScopeError(f'{file}: budgetBytes muss eine positive ganze Zahl sein')
    pages = data.get('publicPages')
    if not isinstance(pages, list) or not pages:
        raise ScopeError(f'{file}: publicPages muss eine nicht-leere Liste sein')
    for index, entry in enumerate(pages):
        if not isinstance(entry, dict):
            raise ScopeError(f'{file}: publicPages[{index}] muss ein Objekt sein')
        _reason(entry, file, index, 'publicPages')
        if not isinstance(entry.get('include'), bool):
            raise ScopeError(f'{file}: publicPages[{index}].include muss true oder false sein')
        exact = entry.get('paths', [])
        prefixes = entry.get('prefixes', [])
        if not isinstance(exact, list) or not isinstance(prefixes, list):
            raise ScopeError(f'{file}: publicPages[{index}] braucht Listen paths/prefixes')
        values = exact + prefixes
        if not values:
            raise ScopeError(f'{file}: publicPages[{index}] braucht mindestens einen Pfad')
        for value in values:
            if not isinstance(value, str) or not value.startswith('/'):
                raise ScopeError(f'{file}: publicPages[{index}] enthält ungültigen Pfad {value!r}')
    documents = data.get('documents')
    if not isinstance(documents, list) or not documents:
        raise ScopeError(f'{file}: documents muss eine nicht-leere Liste sein')
    seen_docs: set[str] = set()
    for index, entry in enumerate(documents):
        if not isinstance(entry, dict):
            raise ScopeError(f'{file}: documents[{index}] muss ein Objekt sein')
        _reason(entry, file, index, 'documents')
        if not isinstance(entry.get('include'), bool):
            raise ScopeError(f'{file}: documents[{index}].include muss true oder false sein')
        doc_path = entry.get('path')
        if not isinstance(doc_path, str) or not doc_path or doc_path.startswith('/') or '..' in Path(doc_path).parts:
            raise ScopeError(f'{file}: documents[{index}].path ist ungültig: {doc_path!r}')
        if doc_path in seen_docs:
            raise ScopeError(f'{file}: Dokument doppelt konfiguriert: {doc_path}')
        seen_docs.add(doc_path)
        target = ROOT / doc_path
        if entry['include'] and not target.is_file():
            raise ScopeError(f'{file}: freigegebenes Dokument fehlt: {doc_path}')
    expected_docs = {'README.md'} | {
        item.relative_to(ROOT).as_posix() for item in (ROOT / 'docs').glob('*.md')
    }
    missing = sorted(expected_docs - seen_docs)
    unknown = sorted(seen_docs - expected_docs)
    if missing:
        raise ScopeError(f'{file}: Dokumente fehlen im Suchumfang: {", ".join(missing)}')
    if unknown:
        raise ScopeError(f'{file}: unbekannte Dokumente im Suchumfang: {", ".join(unknown)}')
    return data


def page_in_scope(scope: dict, route: str) -> bool:
    for entry in scope.get('publicPages', []):
        if not entry.get('include') and route in entry.get('paths', []):
            return False
    for entry in scope.get('publicPages', []):
        if not entry.get('include'):
            continue
        if route in entry.get('paths', []):
            return True
        if any(route.startswith(prefix) for prefix in entry.get('prefixes', [])):
            return True
    return False


def selected_document_paths(scope: dict) -> list[str]:
    return sorted(entry['path'] for entry in scope.get('documents', []) if entry.get('include'))
