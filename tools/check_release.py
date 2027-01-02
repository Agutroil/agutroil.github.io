#!/usr/bin/env python3
"""Verify a live deployment against the built site and central version sources.

Checks HTTP status and byte size for the public entry points, the search index
and an expected 404 case. Compares live portfolio and Faltora versions with the
central sources, rejects any hit for the blocked next Faltora version and runs
the live browser search audit (`tools/check_search.py --live`). Writes a JSON
measurement report and a short HTML overview. Network failures are reported
clearly and cause exit code 1; nothing is silently treated as passed.
"""
from __future__ import annotations

import argparse
from html import unescape
import json
from pathlib import Path
import platform
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

from measurement_report import attach_measurement, write_report_files
from site_assets import ROOT
from site_content import portfolio_version

BASE = 'https://agutroil.github.io'
PATH_FILES = {
    '/': 'index.html',
    '/en/': 'en/index.html',
    '/projekte/faltora/': 'projekte/faltora/index.html',
    '/changelog/': 'changelog/index.html',
    '/suche/': 'suche/index.html',
    '/en/search/': 'en/search/index.html',
    '/assets/search-index.json': 'assets/search-index.json',
}
NOT_FOUND_PATH = '/release-check-404/'
USER_AGENT = 'agutroil-portfolio-check-release/1.0'


def fetch(url: str, timeout: float = 30.0) -> tuple[int | None, bytes, str]:
    request = urllib.request.Request(url, headers={'User-Agent': USER_AGENT, 'Cache-Control': 'no-cache'})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return getattr(response, 'status', 200), response.read(), ''
    except urllib.error.HTTPError as error:
        try:
            body = error.read()
        except Exception:
            body = b''
        return error.code, body, ''
    except Exception as error:  # network errors must fail clearly, never pass silently
        return None, b'', f'{type(error).__name__}: {error}'


def _central_versions() -> dict:
    versions = json.loads((ROOT / 'tools/content/versions.json').read_text(encoding='utf-8'))
    release = json.loads((ROOT / 'tools/faltora-freigabe.json').read_text(encoding='utf-8'))
    faltora = versions.get('startingPoint')
    if not isinstance(faltora, str) or not faltora:
        raise ValueError('versions.json enthält keinen startingPoint')
    limit = release.get('abgenommen_bis', '')
    major, minor = (int(part) for part in limit.split('.')[:2])
    return {
        'portfolio': portfolio_version(),
        'faltora': faltora,
        'releaseLimit': limit,
        'blockedVersion': f'{major}.{minor + 1:02d}',
    }


def _run_attempt(base: str, timeout: float, blocked_version: str) -> dict:
    errors: list[str] = []
    checks: list[dict] = []
    expected_bytes = {}
    for route, relative in PATH_FILES.items():
        local_path = ROOT / relative
        if not local_path.is_file():
            errors.append(f'lokale Datei fehlt: {relative}')
            expected_bytes[route] = None
        else:
            expected_bytes[route] = local_path.stat().st_size
    bodies: dict[str, bytes] = {}
    for route in PATH_FILES:
        status, body, network_error = fetch(base + route, timeout)
        bodies[route] = body
        expected_size = expected_bytes.get(route)
        if network_error or status is None:
            errors.append(f'Netzwerkfehler bei {route}: {network_error or "keine Antwort"}')
            checks.append({'route': route, 'status': None, 'bytes': len(body),
                           'expectedStatus': 200, 'expectedBytes': expected_size,
                           'result': 'fail', 'error': network_error})
            continue
        status_ok = status == 200
        size_ok = expected_size is not None and len(body) == expected_size
        if not status_ok:
            errors.append(f'{route}: HTTP-Status {status}, erwartet 200')
        if expected_size is None:
            errors.append(f'{route}: lokale Vergleichsdatei fehlt')
        elif not size_ok:
            errors.append(f'{route}: {len(body)} Bytes live, erwartet {expected_size} Bytes')
        checks.append({'route': route, 'status': status, 'bytes': len(body),
                       'expectedStatus': 200, 'expectedBytes': expected_size,
                       'result': 'pass' if status_ok and size_ok else 'fail'})
    status404, body404, network_error404 = fetch(base + NOT_FOUND_PATH, timeout)
    if network_error404 or status404 is None:
        errors.append(f'Netzwerkfehler bei {NOT_FOUND_PATH}: {network_error404 or "keine Antwort"}')
        checks.append({'route': NOT_FOUND_PATH, 'status': None, 'bytes': len(body404),
                       'expectedStatus': 404, 'expectedBytes': None,
                       'result': 'fail', 'error': network_error404})
    else:
        ok404 = status404 == 404
        if not ok404:
            errors.append(f'{NOT_FOUND_PATH}: HTTP-Status {status404}, erwartet 404')
        checks.append({'route': NOT_FOUND_PATH, 'status': status404, 'bytes': len(body404),
                       'expectedStatus': 404, 'expectedBytes': None,
                       'result': 'pass' if ok404 else 'fail'})

    # Live portfolio and Faltora versions from the deployed search index and home pages.
    live_portfolio = None
    live_faltora_tokens: set[str] = set()
    index_payload = None
    if '/assets/search-index.json' in bodies and bodies['/assets/search-index.json']:
        try:
            index_payload = json.loads(bodies['/assets/search-index.json'])
            live_portfolio = index_payload.get('portfolioVersion')
        except ValueError as error:
            errors.append(f'Live-Suchindex ist kein gültiges JSON: {error}')
    html_parts = [bodies.get(route, b'').decode('utf-8', errors='ignore')
                  for route in ('/', '/projekte/faltora/')]
    for text in html_parts:
        live_faltora_tokens.update(re.findall(r'Faltora\s+(\d+\.\d+\.\d+)', unescape(text)))
    return {
        'errors': errors,
        'checks': checks,
        'bodies': bodies,
        'index_payload': index_payload,
        'livePortfolio': live_portfolio,
        'liveFaltoraTokens': sorted(live_faltora_tokens),
    }


def _version_checks(attempt: dict, central: dict) -> tuple[list[dict], list[str]]:
    errors: list[str] = []
    checks: list[dict] = []
    expected_portfolio = central['portfolio']
    live_portfolio = attempt.get('livePortfolio')
    portfolio_ok = live_portfolio == expected_portfolio
    if not portfolio_ok:
        errors.append(f'Portfolio-Version live {live_portfolio!r}, zentral erwartet {expected_portfolio!r}')
    checks.append({'route': '/assets/search-index.json#portfolioVersion', 'metric': 'portfolioVersion',
                   'live': live_portfolio, 'expected': expected_portfolio,
                   'result': 'pass' if portfolio_ok else 'fail'})
    expected_faltora = central['faltora']
    tokens = set(attempt.get('liveFaltoraTokens', []))
    faltora_ok = expected_faltora in tokens
    if not faltora_ok:
        errors.append(f'Faltora-Version live nicht gefunden: erwartet {expected_faltora!r}, gefunden {sorted(tokens)}')
    checks.append({'route': '/ + /projekte/faltora/', 'metric': 'faltoraVersion',
                   'live': sorted(tokens), 'expected': expected_faltora,
                   'result': 'pass' if faltora_ok else 'fail'})
    blocked = central['blockedVersion']
    pattern = re.compile(r'(?<![\d.])' + re.escape(blocked) + r'(?:\.\d+)?(?![\d])')
    hits = 0
    sources = []
    for route, body in attempt.get('bodies', {}).items():
        text = body.decode('utf-8', errors='ignore')
        count = len(pattern.findall(text))
        if count:
            sources.append({'route': route, 'hits': count})
        hits += count
    payload = attempt.get('index_payload')
    entry_hits = 0
    if isinstance(payload, dict) and isinstance(payload.get('entries'), list):
        for entry in payload['entries']:
            blob = json.dumps(entry, ensure_ascii=False)
            count = len(pattern.findall(blob))
            if count:
                entry_hits += count
    hits += entry_hits
    blocked_ok = hits == 0
    if not blocked_ok:
        errors.append(f'Gesperrte Folgeversion {blocked}: {hits} Treffer live gefunden ({sources})')
    checks.append({'route': 'live', 'metric': f'hits for blocked version {blocked}',
                   'live': hits, 'expected': 0, 'result': 'pass' if blocked_ok else 'fail'})
    return checks, errors


def run_live_search_audit(timeout: int = 900) -> tuple[dict, list[str], dict]:
    details: dict = {'status': 'failed', 'exitcode': 1, 'browsers': []}
    errors: list[str] = []
    with tempfile.TemporaryDirectory() as directory:
        report_path = Path(directory) / 'search-live.json'
        command = [sys.executable, str(ROOT / 'tools/check_search.py'), '--live', '--json', str(report_path)]
        try:
            result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=timeout)
        except Exception as error:
            errors.append(f'check_search.py --live konnte nicht gestartet werden: {error}')
            return details, errors, details
        if report_path.is_file():
            try:
                report = json.loads(report_path.read_text(encoding='utf-8'))
                details['report'] = {
                    'tool': report.get('tool'),
                    'version': report.get('version'),
                    'browsers': report.get('browsers', []),
                    'errors': report.get('errors', []),
                    'index': report.get('live', {}).get('index') if isinstance(report.get('live'), dict) else report.get('index'),
                }
                details['browsers'] = report.get('browsers', [])
            except ValueError as error:
                errors.append(f'check_search.py --live Bericht nicht lesbar: {error}')
        details['exitcode'] = result.returncode
        details['status'] = 'passed' if result.returncode == 0 else 'failed'
        if result.returncode != 0:
            lines = [line.strip() for line in (result.stdout + '\n' + result.stderr).splitlines()
                     if line.strip().startswith('FEHLER:')]
            if not lines:
                lines = (result.stdout + '\n' + result.stderr).strip().splitlines()[-5:]
            errors.append('check_search.py --live Exitcode ' + str(result.returncode) + ': ' + '; '.join(lines))
    return details, errors, details


def run_check(base: str = BASE, wait_seconds: int = 0, timeout: float = 30.0,
              run_search: bool = True) -> tuple[dict, int]:
    errors: list[str] = []
    try:
        central = _central_versions()
    except Exception as error:
        return {'status': 'failed', 'exitcode': 1, 'errors': [f'zentrale Versionen nicht lesbar: {error}']}, 1
    attempts = 0
    attempt: dict = {}
    version_checks: list[dict] = []
    version_errors: list[str] = []
    deadline = time.monotonic() + max(0, wait_seconds)
    while True:
        attempts += 1
        attempt = _run_attempt(base, timeout, central['blockedVersion'])
        version_checks, version_errors = _version_checks(attempt, central)
        if not attempt['errors'] and not version_errors:
            break
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            break
        time.sleep(min(5.0, remaining))
    errors.extend(attempt.get('errors', []))
    errors.extend(version_errors)
    search_details: dict = {'status': 'unverified', 'reason': 'nicht ausgeführt', 'exitcode': None}
    search_errors: list[str] = []
    if run_search and not errors:
        search_details, search_errors, _ = run_live_search_audit()
        errors.extend(search_errors)
    elif run_search and errors:
        search_details = {'status': 'unverified', 'reason': 'HTTP- oder Versionsprüfung fehlgeschlagen',
                          'exitcode': None}
    measurements: list[dict] = []
    for check in attempt.get('checks', []):
        measurements.append({
            'profile': 'release', 'browser': 'HTTP', 'route': check['route'], 'term': None,
            'metric': 'httpStatus', 'median': check['status'], 'best': None, 'worst': None,
            'count': None, 'limit': check['expectedStatus'], 'result': check['result'],
        })
        measurements.append({
            'profile': 'release', 'browser': 'HTTP', 'route': check['route'], 'term': None,
            'metric': 'bytes', 'median': check['bytes'], 'best': None, 'worst': None,
            'count': None, 'limit': check['expectedBytes'], 'result': check['result'],
        })
    for check in version_checks:
        measurements.append({
            'profile': 'release', 'browser': 'HTTP', 'route': check['route'], 'term': None,
            'metric': check['metric'], 'median': check['live'], 'best': None, 'worst': None,
            'count': None, 'limit': check['expected'], 'result': check['result'],
        })
    measurements.append({
        'profile': 'release', 'browser': 'HTTP', 'route': '/suche/+/en/search/', 'term': None,
        'metric': 'live search audit', 'median': search_details.get('exitcode'), 'best': None,
        'worst': None, 'count': None, 'limit': 0,
        'result': 'pass' if search_details.get('exitcode') == 0 else ('fail' if search_details.get('exitcode') not in (None, 0) else 'null'),
    })
    report = {
        'base': base,
        'status': 'passed' if not errors else 'failed',
        'exitcode': 0 if not errors else 1,
        'attempts': attempts,
        'centralVersions': central,
        'checks': attempt.get('checks', []),
        'versionChecks': version_checks,
        'liveSearch': search_details,
        'errors': errors,
        'toolVersions': {'python': platform.python_version(), 'check_release': '1.0'},
        'liveIndex': {
            'portfolioVersion': attempt.get('livePortfolio'),
            'liveFaltoraTokens': attempt.get('liveFaltoraTokens', []),
            'entries': len(attempt.get('index_payload', {}).get('entries', []))
            if isinstance(attempt.get('index_payload'), dict) else None,
        },
    }
    browsers = list(search_details.get('browsers') or [])
    browsers.append({'name': 'python-urllib', 'version': platform.python_version()})
    attach_measurement(report, 'check_release.py', browsers, measurements)
    return report, report['exitcode']


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', default=BASE, help='Basis-URL der Live-Seite')
    parser.add_argument('--wait-seconds', type=int, default=0,
                        help='auf Deployment warten (Sekunden), z. B. 120')
    parser.add_argument('--timeout', type=float, default=30.0, help='HTTP-Zeitlimit je Anfrage')
    parser.add_argument('--json', type=Path, help='JSON-Bericht schreiben')
    parser.add_argument('--html', type=Path, help='Kurze HTML-Übersicht schreiben')
    parser.add_argument('--skip-live-search', action='store_true',
                        help='nur HTTP-/Versionsprüfung, ohne check_search.py --live')
    args = parser.parse_args()
    report, exitcode = run_check(args.base.rstrip('/'), args.wait_seconds, args.timeout,
                                 not args.skip_live_search)
    if args.json or args.html:
        write_report_files(report, args.json, args.html)
    print(json.dumps({
        'tool': report.get('tool'),
        'version': report.get('version'),
        'status': report.get('status'),
        'exitcode': report.get('exitcode'),
        'attempts': report.get('attempts'),
        'centralVersions': report.get('centralVersions'),
        'liveIndex': report.get('liveIndex'),
        'browsers': report.get('browsers'),
        'liveSearchStatus': (report.get('liveSearch') or {}).get('status'),
        'errors': report.get('errors'),
    }, ensure_ascii=False, indent=2))
    if exitcode:
        print('\n'.join('FEHLER: ' + error for error in report.get('errors', [])))
        return 1
    print('Live-Nachprüfung bestanden: 0 Fehler.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
