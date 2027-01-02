#!/usr/bin/env python3
"""Measure page performance on the local build with 4x CPU and Slow 4G.

The script starts its own local static server, loads each representative page
in a fresh browser context and measures LCP, CLS, TBT, transferred bytes,
request count and image weight. Budgets are checked by default for desktop
(1366x768) and mobile (390x844). Every measured route must keep CLS <= 0.10.
"""
from __future__ import annotations

import argparse
import functools
import http.server
import json
import math
import os
import statistics
import threading
import time
from pathlib import Path

from measurement_report import attach_measurement, write_report_files

ROOT = Path(__file__).resolve().parent.parent
URLS = [
    '/', '/en/',
    '/changelog/', '/en/changelog/',
    '/projekte/', '/en/projects/',
    '/projekte/faltora/', '/en/projects/faltora/',
    '/neuigkeiten/', '/en/news/',
    '/suche/', '/en/search/',
    '/impressum.html', '/legal-notice.html',
    '/404.html',
]
SLOW_4G = {'latency': 150, 'download': 1.6e6, 'upload': 750e3}
CPU_RATE = 4
HARD_CLS_LIMIT = 0.10
MEASURED_RUNS = 3
WARMUP_RUNS = 1

PROFILES: dict[str, dict] = {
    'desktop': {'viewport': {'width': 1366, 'height': 768}, 'label': '1366x768'},
    'mobile': {'viewport': {'width': 390, 'height': 844}, 'label': '390x844'},
}

# Desktop LCP ceilings are derived from the post-P-AW30 median of three cold runs
# (4x CPU, Slow 4G, local ThreadingHTTPServer, no compression): median * 1.20,
# rounded up to the next 50 ms. The raw medians and samples are in
# docs/ABNAHME-1.25.0.md. No ceiling is raised above its previous value.
DESKTOP_LCP_SAFETY_MARGIN = 0.20
DESKTOP_LCP_ROUNDING_MS = 50
DESKTOP_LCP_MEDIANS_MS: dict[str, float] = {
    '/': 900,
    '/en/': 820,
    '/changelog/': 620,
    '/en/changelog/': 620,
    '/projekte/': 884,
    '/en/projects/': 828,
    '/projekte/faltora/': 852,
    '/en/projects/faltora/': 884,
    '/neuigkeiten/': 584,
    '/en/news/': 580,
    '/suche/': 532,
    '/en/search/': 552,
    '/impressum.html': 608,
    '/legal-notice.html': 608,
    '/404.html': 752,
}


def derive_desktop_lcp_budget(median_ms: float) -> int:
    """Return the rounded LCP ceiling for a measured median."""
    scaled = median_ms * (1 + DESKTOP_LCP_SAFETY_MARGIN)
    return int(math.ceil(scaled / DESKTOP_LCP_ROUNDING_MS) * DESKTOP_LCP_ROUNDING_MS)


# Desktop budgets: LCP in milliseconds, CLS score (unitless), total transferred bytes.
# LCP values come from derive_desktop_lcp_budget(); CLS and byte limits are unchanged.
DESKTOP_BUDGETS: dict[str, dict[str, float]] = {
    '/': {'lcp_ms': 1100, 'cls': 0.01, 'bytes_total': 250000},
    '/en/': {'lcp_ms': 1000, 'cls': 0.01, 'bytes_total': 250000},
    '/changelog/': {'lcp_ms': 750, 'cls': 0.04, 'bytes_total': 185000},
    '/en/changelog/': {'lcp_ms': 750, 'cls': 0.04, 'bytes_total': 180000},
    '/projekte/': {'lcp_ms': 1100, 'cls': 0.06, 'bytes_total': 135000},
    '/en/projects/': {'lcp_ms': 1000, 'cls': 0.06, 'bytes_total': 135000},
    '/projekte/faltora/': {'lcp_ms': 1050, 'cls': 0.17, 'bytes_total': 220000},
    '/en/projects/faltora/': {'lcp_ms': 1100, 'cls': 0.17, 'bytes_total': 220000},
    '/neuigkeiten/': {'lcp_ms': 750, 'cls': 0.05, 'bytes_total': 100000},
    '/en/news/': {'lcp_ms': 700, 'cls': 0.05, 'bytes_total': 100000},
    '/suche/': {'lcp_ms': 650, 'cls': 0.01, 'bytes_total': 620000},
    '/en/search/': {'lcp_ms': 700, 'cls': 0.01, 'bytes_total': 620000},
    '/impressum.html': {'lcp_ms': 750, 'cls': 0.01, 'bytes_total': 35000},
    '/legal-notice.html': {'lcp_ms': 750, 'cls': 0.01, 'bytes_total': 35000},
    '/404.html': {'lcp_ms': 950, 'cls': 0.01, 'bytes_total': 70000},
}

# Mobile budgets: hard LCP ceilings measured at 390x844, 4x CPU and Slow 4G.
# The same HARD_CLS_LIMIT (<= 0.10) applies to every route on both profiles.
MOBILE_BUDGETS: dict[str, dict[str, float]] = {
    '/': {'lcp_ms': 1300},
    '/en/': {'lcp_ms': 1250},
    '/changelog/': {'lcp_ms': 1200},
    '/en/changelog/': {'lcp_ms': 1200},
    '/projekte/': {'lcp_ms': 1150},
    '/en/projects/': {'lcp_ms': 1300},
    '/projekte/faltora/': {'lcp_ms': 1150},
    '/en/projects/faltora/': {'lcp_ms': 1150},
    '/neuigkeiten/': {'lcp_ms': 1100},
    '/en/news/': {'lcp_ms': 1100},
    '/suche/': {'lcp_ms': 1300},
    '/en/search/': {'lcp_ms': 1250},
    '/impressum.html': {'lcp_ms': 1000},
    '/legal-notice.html': {'lcp_ms': 1000},
    '/404.html': {'lcp_ms': 1000},
}
BUDGETS = DESKTOP_BUDGETS

INIT_JS = r"""
(() => {
  window.__perf = {lcp: 0, cls: 0, tbt: 0, longtasks: []};
  try {
    new PerformanceObserver(list => {
      for (const entry of list.getEntries()) window.__perf.lcp = entry.startTime || 0;
    }).observe({type: 'largest-contentful-paint', buffered: true});
  } catch (e) {}
  try {
    new PerformanceObserver(list => {
      for (const entry of list.getEntries()) {
        if (!entry.hadRecentInput) window.__perf.cls += entry.value || 0;
      }
    }).observe({type: 'layout-shift', buffered: true});
  } catch (e) {}
  try {
    new PerformanceObserver(list => {
      for (const entry of list.getEntries()) {
        const d = entry.duration || 0;
        window.__perf.longtasks.push(d);
        if (d > 50) window.__perf.tbt += d - 50;
      }
    }).observe({type: 'longtask', buffered: true});
  } catch (e) {}
})();
"""


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass


def start_server() -> tuple[http.server.ThreadingHTTPServer, int]:
    handler = functools.partial(QuietHandler, directory=str(ROOT))
    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, port


def browser_path() -> str | None:
    env = os.getenv('TEST_CHROME')
    if env:
        return env
    candidate = Path('/usr/bin/google-chrome')
    return str(candidate) if candidate.is_file() else None


def measure_page_once(browser, base: str, path: str, profile: str = 'desktop') -> dict:
    if profile not in PROFILES:
        raise ValueError(f'unknown profile: {profile}')
    context = browser.new_context(viewport=PROFILES[profile]['viewport'], device_scale_factor=1)
    page = context.new_page()
    cdp = context.new_cdp_session(page)
    cdp.send('Network.enable')
    cdp.send('Network.setCacheDisabled', {'cacheDisabled': True})
    cdp.send('Network.emulateNetworkConditions', {
        'offline': False,
        'latency': SLOW_4G['latency'],
        'downloadThroughput': SLOW_4G['download'] / 8,
        'uploadThroughput': SLOW_4G['upload'] / 8,
    })
    cdp.send('Emulation.setCPUThrottlingRate', {'rate': CPU_RATE})
    page.add_init_script(INIT_JS)

    resources: dict[str, dict] = {}
    finished: dict[str, float] = {}

    def on_response(params):
        req = params.get('response', {})
        resources[params['requestId']] = {
            'url': params.get('response', {}).get('url', ''),
            'type': params.get('type', ''),
            'status': req.get('status', 0),
        }

    def on_finished(params):
        finished[params['requestId']] = float(params.get('encodedDataLength', 0))

    cdp.on('Network.responseReceived', on_response)
    cdp.on('Network.loadingFinished', on_finished)

    started = time.perf_counter()
    response = page.goto(base + path, wait_until='load', timeout=90000)
    try:
        page.wait_for_load_state('networkidle', timeout=20000)
    except Exception:
        pass
    page.wait_for_timeout(900)
    perf = page.evaluate('() => window.__perf')
    transferred = 0.0
    image_bytes = 0.0
    requests = 0
    image_requests = 0
    for request_id, info in resources.items():
        if not info['url'].startswith('http'):
            continue
        size = finished.get(request_id, 0.0)
        requests += 1
        transferred += size
        if info['type'] == 'Image':
            image_bytes += size
            image_requests += 1
    result = {
        'profile': profile,
        'path': path,
        'status': response.status if response else None,
        'lcp_ms': round(float(perf.get('lcp', 0.0)), 1),
        'cls': round(float(perf.get('cls', 0.0)), 4),
        'tbt_ms': round(float(perf.get('tbt', 0.0)), 1),
        'bytes_total': int(round(transferred)),
        'requests': requests,
        'image_bytes': int(round(image_bytes)),
        'image_requests': image_requests,
        'wall_seconds': round(time.perf_counter() - started, 2),
    }
    context.close()
    return result


def measure_page(browser, base: str, path: str, profile: str = 'desktop') -> dict:
    """Measure one page: discard one warm-up run, then take the median of three runs."""
    for _ in range(WARMUP_RUNS):
        measure_page_once(browser, base, path, profile=profile)
    samples = [measure_page_once(browser, base, path, profile=profile) for _ in range(MEASURED_RUNS)]
    result = dict(samples[0])
    result['samples'] = samples
    result['sample_count'] = len(samples)
    result['discarded_warmup_runs'] = WARMUP_RUNS
    for key in ('lcp_ms', 'cls', 'tbt_ms', 'bytes_total', 'requests', 'image_bytes', 'image_requests'):
        values = [sample[key] for sample in samples]
        median = statistics.median(values)
        if key == 'cls':
            result[key] = round(float(median), 4)
        elif isinstance(values[0], float):
            result[key] = round(float(median), 1)
        else:
            result[key] = int(round(float(median)))
        result[key + '_min'] = min(values)
        result[key + '_max'] = max(values)
    result['wall_seconds'] = round(sum(sample['wall_seconds'] for sample in samples), 2)
    result['median'] = {key: result[key] for key in ('lcp_ms', 'cls', 'tbt_ms', 'bytes_total')}
    result['min'] = {'lcp_ms': result['lcp_ms_min'], 'cls': result['cls_min'], 'bytes_total': result['bytes_total_min']}
    result['max'] = {'lcp_ms': result['lcp_ms_max'], 'cls': result['cls_max'], 'bytes_total': result['bytes_total_max']}
    return result


def run_with_version(urls: list[str], base_url: str | None = None,
                     profile: str = 'desktop') -> tuple[list[dict], str | None]:
    server = None
    if base_url:
        base = base_url.rstrip('/')
    else:
        server, port = start_server()
        base = f'http://127.0.0.1:{port}'
    version = None
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=browser_path(), args=['--no-sandbox'])
            version = browser.version
            results = [measure_page(browser, base, path, profile=profile) for path in urls]
            browser.close()
    finally:
        if server is not None:
            server.shutdown()
            server.server_close()
    return results, version


def run(urls: list[str], base_url: str | None = None, profile: str = 'desktop') -> list[dict]:
    return run_with_version(urls, base_url=base_url, profile=profile)[0]


def build_performance_measurements(results_by_profile: dict[str, list[dict]],
                                   budgets_by_profile: dict[str, dict[str, dict[str, float]]],
                                   profiles: list[str], urls: list[str],
                                   browser_name: str, browser_version: str | None) -> list[dict]:
    rows: list[dict] = []
    for profile in profiles:
        by_path = {row.get('path'): row for row in results_by_profile.get(profile, [])}
        budgets = budgets_by_profile.get(profile, {})
        for path in urls:
            measured = by_path.get(path)
            budget = budgets.get(path, {})
            limits = {
                'lcp_ms': budget.get('lcp_ms'),
                'cls': min([value for value in (budget.get('cls'), HARD_CLS_LIMIT)
                            if value is not None]) if budget.get('cls') is not None else HARD_CLS_LIMIT,
                'bytes_total': budget.get('bytes_total'),
            }
            for metric in ('lcp_ms', 'cls', 'bytes_total'):
                value = measured.get(metric) if measured else None
                limit = limits.get(metric)
                if value is None:
                    median = best = worst = count = result = None
                else:
                    median = value
                    best = measured.get(metric + '_min', value)
                    worst = measured.get(metric + '_max', value)
                    count = measured.get('sample_count', 1)
                    result = None if limit is None else ('pass' if value <= limit else 'fail')
                rows.append({
                    'browser': browser_name,
                    'browserVersion': browser_version,
                    'profile': profile,
                    'locale': None,
                    'route': path,
                    'term': None,
                    'metric': metric,
                    'median': median,
                    'best': best,
                    'worst': worst,
                    'count': count,
                    'limit': limit,
                    'result': result,
                })
    return rows


def check_budgets(results: list[dict], budgets: dict[str, dict[str, float]]) -> list[str]:
    errors: list[str] = []
    for row in results:
        if row['cls'] > HARD_CLS_LIMIT:
            errors.append(f"{row['path']}: cls {row['cls']} > hard limit {HARD_CLS_LIMIT}")
        budget = budgets.get(row['path'])
        if not budget:
            continue
        for metric in ('lcp_ms', 'cls', 'bytes_total'):
            if metric in budget and row[metric] > budget[metric]:
                errors.append(f"{row['path']}: {metric} {row[metric]} > budget {budget[metric]}")
    return errors


def print_table(results: list[dict]) -> None:
    headers = ['Seite', 'LCP Median', 'LCP min/max', 'CLS Median', 'CLS min/max', 'TBT Median',
               'Bytes Median', 'Bytes min/max', 'Anfragen', 'Bild-Bytes', 'Bild-Anfr.']
    rows = [[r['path'], f"{r['lcp_ms']:.1f}",
             f"{r.get('lcp_ms_min', r['lcp_ms']):.1f}/{r.get('lcp_ms_max', r['lcp_ms']):.1f}",
             f"{r['cls']:.4f}", f"{r.get('cls_min', r['cls']):.4f}/{r.get('cls_max', r['cls']):.4f}",
             f"{r['tbt_ms']:.1f}", str(r['bytes_total']),
             f"{r.get('bytes_total_min', r['bytes_total'])}/{r.get('bytes_total_max', r['bytes_total'])}",
             str(r['requests']), str(r['image_bytes']), str(r['image_requests'])]
            for r in results]
    widths = [max(len(headers[i]), *(len(row[i]) for row in rows)) for i in range(len(headers))]
    def line(items):
        return '| ' + ' | '.join(str(items[i]).ljust(widths[i]) for i in range(len(items))) + ' |'
    print(line(headers))
    print('|' + '|'.join('-' * (w + 2) for w in widths) + '|')
    for row in rows:
        print(line(row))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--json', '--report', dest='json', type=Path,
                        help='write a JSON measurement report')
    parser.add_argument('--html', type=Path, help='write a readable HTML overview (default next to JSON)')
    parser.add_argument('--no-gate', action='store_true', help='measure and print only, do not fail on budgets')
    parser.add_argument('--base-url', help='use an already running local server instead of starting one')
    parser.add_argument('--paths', nargs='*', help='optional subset of paths for diagnostics')
    parser.add_argument('--profile', choices=['desktop', 'mobile', 'all'], default='all')
    args = parser.parse_args(argv)
    profiles = ['desktop', 'mobile'] if args.profile == 'all' else [args.profile]
    urls = args.paths or URLS
    all_results: dict[str, list[dict]] = {}
    all_budgets: dict[str, dict[str, dict[str, float]]] = {}
    errors: list[str] = []
    browser_version: str | None = None
    for profile in profiles:
        print(f"=== {profile} ({PROFILES[profile]['label']}) ===")
        results, measured_version = run_with_version(urls, base_url=args.base_url, profile=profile)
        if measured_version is not None:
            browser_version = measured_version
        all_results[profile] = results
        budgets = DESKTOP_BUDGETS if profile == 'desktop' else MOBILE_BUDGETS
        all_budgets[profile] = budgets
        print_table(results)
        if not args.no_gate:
            errors.extend(f'{profile}: {error}' for error in check_budgets(results, budgets))
            missing = [path for path in URLS if path not in {r['path'] for r in results}]
            if missing:
                errors.append(f'{profile}: fehlende Messungen: ' + ', '.join(missing))
    payload = {
        'method': {
            'cpu_throttle': CPU_RATE,
            'network': 'Slow 4G (1.6 Mbps down / 750 kbps up / 150 ms RTT)',
            'server': args.base_url or 'local ThreadingHTTPServer, no compression',
            'cache': 'disabled',
            'hard_cls_limit': HARD_CLS_LIMIT,
            'runs_per_page': MEASURED_RUNS,
            'discarded_warmup_runs': WARMUP_RUNS,
            'aggregation': 'median of 3 measured runs after 1 discarded warm-up run',
            'profiles': {name: PROFILES[name]['label'] for name in profiles},
        },
        'profiles': {name: {'results': all_results[name], 'budgets': all_budgets[name]} for name in profiles},
        'results': [row for name in profiles for row in all_results[name]],
        'budgets': all_budgets,
    }
    if args.json or args.html:
        browsers = [{'name': 'chromium', 'version': browser_version}] if browser_version else []
        measurements = build_performance_measurements(
            all_results, all_budgets, profiles, urls, 'chromium', browser_version)
        attach_measurement(payload, 'check_performance.py', browsers, measurements)
        write_report_files(payload, args.json, args.html)
    if not args.no_gate:
        if errors:
            print('\n'.join(errors))
            print('Leistungs-Budgets überschritten.')
            return 1
        print('Leistungs-Budgets bestanden.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
