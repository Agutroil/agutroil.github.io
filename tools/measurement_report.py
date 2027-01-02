"""Shared measurement document and self-contained HTML overview writer.

The JSON document contains only measured values; missing values stay null.
The HTML overview uses embedded CSS only, without external fonts or scripts.
"""
from __future__ import annotations

from datetime import datetime, timezone
from html import escape
import json
from pathlib import Path

from site_content import portfolio_version


def utc_date() -> str:
    return datetime.now(timezone.utc).isoformat(timespec='seconds').replace('+00:00', 'Z')


def attach_measurement(payload: dict, tool: str, browsers: list[dict], measurements: list[dict]) -> dict:
    cleaned = [item for item in browsers if item]
    existing = payload.get('browser')
    if isinstance(existing, dict) and existing.get('engine'):
        existing.setdefault('name', existing.get('engine'))
        existing.setdefault('version', existing.get('engine_version'))
        primary = existing
    else:
        primary = cleaned[0] if cleaned else {'name': None, 'version': None}
    payload.update({
        'tool': tool,
        'version': portfolio_version(),
        'date': utc_date(),
        'browser': primary,
        'browsers': cleaned,
        'measurements': measurements,
    })
    return payload


def write_report_files(payload: dict, json_path: Path | str | None = None,
                       html_path: Path | str | None = None) -> Path | None:
    written_html = None
    if json_path:
        target = Path(json_path)
        target.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        if html_path is None:
            html_path = target.with_suffix('.html')
    if html_path:
        written_html = Path(html_path)
        written_html.write_text(render_html(payload), encoding='utf-8')
    return written_html


def _format(value, metric: str) -> str:
    if value is None:
        return 'null'
    if isinstance(value, bool):
        return 'true' if value else 'false'
    if isinstance(value, float):
        if metric == 'cls':
            return f'{value:.4f}'
        return f'{value:.2f}'
    return str(value)


def render_html(payload: dict) -> str:
    tool = payload.get('tool') or 'Messbericht'
    version = payload.get('version')
    date = payload.get('date')
    browsers = payload.get('browsers') or []
    browser_text = ', '.join(
        f"{item.get('name')} {item.get('version') if item.get('version') is not None else 'null'}"
        for item in browsers) or 'null'
    rows = payload.get('measurements') or []
    body_rows = []
    for row in rows:
        metric = str(row.get('metric') or '')
        result = row.get('result')
        result_text = 'null' if result is None else str(result)
        result_class = 'null' if result is None else ('pass' if result == 'pass' else 'fail')
        cells = [
            ('profile', row.get('profile')),
            ('browser', f"{row.get('browser')} {row.get('browserVersion')}"),
            ('route', row.get('route')),
            ('term', row.get('term')),
            ('metric', metric),
            ('median', _format(row.get('median'), metric)),
            ('best', _format(row.get('best'), metric)),
            ('worst', _format(row.get('worst'), metric)),
            ('count', _format(row.get('count'), metric)),
            ('limit', _format(row.get('limit'), metric)),
            ('result', result_text),
        ]
        rendered = []
        for name, value in cells:
            text = 'null' if value is None else str(value)
            css = f' class="{result_class}"' if name == 'result' else ''
            rendered.append(f'<td{css}>{escape(text)}</td>')
        body_rows.append('<tr>' + ''.join(rendered) + '</tr>')
    table_body = '\n'.join(body_rows) if body_rows else (
        '<tr><td colspan="11">Keine Messungen vorhanden (null).</td></tr>')
    return f"""<!doctype html>
<html lang="de">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Messbericht {escape(str(tool))}</title>
<style>
:root {{ color-scheme: light dark; }}
body {{ font-family: system-ui, -apple-system, "Segoe UI", sans-serif; margin: 2rem; line-height: 1.45; }}
h1 {{ font-size: 1.5rem; }}
.meta {{ display: flex; flex-wrap: wrap; gap: 0.5rem 1.5rem; margin-bottom: 1rem; }}
table {{ border-collapse: collapse; width: 100%; font-size: 0.9rem; }}
th, td {{ border: 1px solid #888; padding: 0.35rem 0.5rem; text-align: left; vertical-align: top; }}
th {{ background: rgba(127, 127, 127, 0.18); }}
td.pass {{ color: #176b2c; font-weight: 600; }}
td.fail {{ color: #a30000; font-weight: 700; }}
td.null {{ color: #777; }}
@media (prefers-color-scheme: dark) {{
  td.pass {{ color: #72d68a; }}
  td.fail {{ color: #ff7b7b; }}
  td.null {{ color: #aaa; }}
}}
</style>
</head>
<body>
<h1>Messbericht: {escape(str(tool))}</h1>
<div class="meta">
<span><strong>Werkzeug:</strong> {escape(str(tool))}</span>
<span><strong>Version:</strong> {escape(str(version) if version is not None else 'null')}</span>
<span><strong>Datum:</strong> {escape(str(date) if date is not None else 'null')}</span>
<span><strong>Browser:</strong> {escape(browser_text)}</span>
</div>
<table>
<thead>
<tr>
<th>Profil</th><th>Browser</th><th>Route</th><th>Begriff</th><th>Metrik</th>
<th>Median</th><th>Bester Wert</th><th>Schlechtester Wert</th><th>Anzahl</th>
<th>Grenzwert</th><th>Ergebnis</th>
</tr>
</thead>
<tbody>
{table_body}
</tbody>
</table>
</body>
</html>
"""
