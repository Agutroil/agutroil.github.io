#!/usr/bin/env python3
"""Static accessibility audit for the 30 public portfolio pages (WCAG 2.1 AA).

This check is local only and does not replace manual tests with real screen
readers or devices. It verifies structure, names, references, focus styles,
reduced-motion rules and the documented contrast pairs.
"""
from __future__ import annotations

from functools import partial
import http.server
import json
import os
import re
import threading
from html.parser import HTMLParser
from pathlib import Path

from check_seo import PAIRS, file_for
from site_assets import ROOT

URLS = list(dict.fromkeys(list(PAIRS) + ['/404.html', '/Nythara/', '/impressum.html', '/datenschutz.html', '/legal-notice.html', '/privacy.html']))
URLS = [u for u in URLS if u in PAIRS or u in {'/404.html', '/Nythara/'}]
assert len(URLS) == 30

VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'param', 'source', 'track', 'wbr'}


class Node:
    def __init__(self, tag, attrs, parent=None):
        self.tag = tag
        self.attrs = attrs
        self.parent = parent
        self.children = []

    def get(self, name, default=''):
        return self.attrs.get(name, default)

    def has(self, name):
        return name in self.attrs

    def walk(self):
        yield self
        for child in self.children:
            if isinstance(child, Node):
                yield from child.walk()

    def text(self, skip=('script', 'style', 'template')):
        parts = []
        for child in self.children:
            if isinstance(child, str):
                parts.append(child)
            elif child.tag not in skip:
                parts.append(child.text(skip))
        return re.sub(r'\s+', ' ', ' '.join(parts)).strip()


class DomParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node('root', {})
        self.stack = [self.root]

    def handle_starttag(self, tag, attrs):
        node = Node(tag.lower(), {k.lower(): (v if v is not None else '') for k, v in attrs}, self.stack[-1])
        self.stack[-1].children.append(node)
        if tag.lower() not in VOID:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        node = Node(tag.lower(), {k.lower(): (v if v is not None else '') for k, v in attrs}, self.stack[-1])
        self.stack[-1].children.append(node)

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag in VOID:
            return
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                break

    def handle_data(self, data):
        self.stack[-1].children.append(data)


def parse(path: Path) -> Node:
    parser = DomParser()
    parser.feed(path.read_text(encoding='utf-8'))
    parser.close()
    return parser.root


def norm(value: str) -> str:
    return re.sub(r'\s+', ' ', value or '').strip()


def accessible_name(node: Node) -> str:
    if norm(node.get('aria-label')):
        return norm(node.get('aria-label'))
    label_ids = norm(node.get('aria-labelledby')).split()
    if label_ids:
        # resolved by caller when ids are available; fall back to text
        pass
    text = node.text()
    if text:
        return text
    alts = [img.get('alt').strip() for img in node.walk() if img.tag == 'img' and img.get('alt', '').strip()]
    return ' '.join(alts).strip()


def hue_hex(value: str) -> str:
    value = value.lstrip('#')
    if len(value) == 3:
        value = ''.join(c * 2 for c in value)
    return '#' + value.lower()


def luminance(hex_color: str) -> float:
    c = [int(hue_hex(hex_color)[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    c = [v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4 for v in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def contrast(a: str, b: str) -> float:
    l1, l2 = luminance(a), luminance(b)
    return round((max(l1, l2) + 0.05) / (min(l1, l2) + 0.05), 2)


# (label, kind, before foreground, before background, after foreground, after background, threshold)
CONTRAST_PAIRS = [
    ('Technik-Filter Trefferanzeige', 'Text', '#c6dbf4', '#eef4fa', '#29415e', '#eef4fa', 4.5),
    ('Fließtext auf Weiß', 'Text', '#29415e', '#ffffff', '#29415e', '#ffffff', 4.5),
    ('Fließtext auf hellem Panel', 'Text', '#29415e', '#f4f9fd', '#29415e', '#f4f9fd', 4.5),
    ('Link auf Weiß', 'Text', '#155578', '#ffffff', '#155578', '#ffffff', 4.5),
    ('Link auf hellem Panel', 'Text', '#155578', '#f4f9fd', '#155578', '#f4f9fd', 4.5),
    ('Rechtstext-Link auf Weiß', 'Text', '#006858', '#ffffff', '#006858', '#ffffff', 4.5),
    ('Rechtstext-Link auf Kontaktfläche', 'Text', '#006858', '#eef7ff', '#006858', '#eef7ff', 4.5),
    ('Link-Hover', 'Text', '#62449e', '#ffffff', '#62449e', '#ffffff', 4.5),
    ('Trust-Label auf hellem Panel', 'Text', '#155578', '#eef4fa', '#155578', '#eef4fa', 4.5),
    ('Mint-Link auf hellem Panel', 'Text', '#006858', '#eef4fa', '#006858', '#eef4fa', 4.5),
    ('Platzhalter im Filterfeld', 'Text', '#546882', '#ffffff', '#546882', '#ffffff', 4.5),
    ('Leermeldung Filter', 'Text', '#5c3d00', '#fff4dd', '#5c3d00', '#fff4dd', 4.5),
    ('Changelog-Link', 'Text', '#155578', '#ffffff', '#155578', '#ffffff', 4.5),
    ('Fußzeile Text', 'Text', '#29415e', '#ffffff', '#29415e', '#ffffff', 4.5),
    ('Fußzeile Link', 'Text', '#155578', '#ffffff', '#155578', '#ffffff', 4.5),
    ('Fußzeile aktuelle Seite', 'Text', '#62449e', '#ffffff', '#62449e', '#ffffff', 4.5),
    ('Primärbutton Text', 'Text', '#ffffff', '#203d68', '#ffffff', '#203d68', 4.5),
    ('Changelog Typ Feature', 'Text', '#075c4e', '#e3f4ef', '#075c4e', '#e3f4ef', 4.5),
    ('Changelog Typ Fix/Status', 'Text', '#7a4a00', '#fff0db', '#7a4a00', '#fff0db', 4.5),
    ('Überschrift auf Weiß', 'Groß', '#132d50', '#ffffff', '#132d50', '#ffffff', 3.0),
    ('Überschrift auf hellem Panel', 'Groß', '#132d50', '#eef4fa', '#132d50', '#eef4fa', 3.0),
    ('Navigationslink', 'Text', '#132d50', '#ffffff', '#132d50', '#ffffff', 4.5),
    ('Karten-/Eingabe-Rahmen (--line)', 'Linie/Rahmen', '#c4d9e8', '#ffffff', '#6f859b', '#ffffff', 3.0),
    ('News-Kartenrahmen', 'Linie/Rahmen', '#d7e6f1', '#ffffff', '#6f859b', '#ffffff', 3.0),
    ('News-Eingaberahmen', 'Linie/Rahmen', '#b9d2e5', '#ffffff', '#6f859b', '#ffffff', 3.0),
    ('Start-Filter Rahmen', 'Linie/Rahmen', '#a7bfd5', '#ffffff', '#6f859b', '#ffffff', 3.0),
    ('Outline-Button Rahmen', 'Linie/Rahmen', '#aac3d7', '#ffffff', '#6f859b', '#ffffff', 3.0),
    ('Filterleisten-Rahmen', 'Linie/Rahmen', '#c4d9e8', '#eef4fa', '#6f859b', '#eef4fa', 3.0),
    ('FAQ offener Rahmen', 'Linie/Rahmen', '#75b8ab', '#effaf7', '#3f7f75', '#effaf7', 3.0),
    ('Projektkarten-Rahmen', 'Linie/Rahmen', '#c4e6dc', '#effaf7', '#6f859b', '#effaf7', 3.0),
    ('Akzentlinie Label', 'Linie/Rahmen', '#359b99', '#eef4fa', '#1f766f', '#eef4fa', 3.0),
    ('Rechtstext Trennlinie', 'Linie/Rahmen', '#d5e5ee', '#ffffff', '#6f859b', '#ffffff', 3.0),
    ('Changelog Trennlinie', 'Linie/Rahmen', '#e1edf5', '#ffffff', '#6f859b', '#ffffff', 3.0),
    ('Leermeldung Rahmen', 'Linie/Rahmen', '#e7c98f', '#fff4dd', '#8a641f', '#fff4dd', 3.0),
    ('Fußzeile Trennlinie', 'Linie/Rahmen', '#c4d9e8', '#ffffff', '#6f859b', '#ffffff', 3.0),
    ('Sprachumschalter Rand', 'Linie/Rahmen', '#e5eff9', '#ffffff', '#6f859b', '#ffffff', 3.0),
    ('Galerie-Werkzeug Rand', 'Linie/Rahmen', '#536781', '#243a56', '#7388aa', '#243a56', 3.0),
    ('Dunkler Outline-Rand', 'Linie/Rahmen', '#43516f', '#111a32', '#5a6c8c', '#111a32', 3.0),
    ('Dunkler Filter-Rand', 'Linie/Rahmen', '#365171', '#102847', '#6a7ea0', '#102847', 3.0),
    ('Galerie-Fokusrahmen', 'Linie/Rahmen', '#ffccab', '#243a56', '#ffccab', '#243a56', 3.0),
    ('Faltora-Kasten Text', 'Text', '#29415e', '#151e37', '#29415e', '#ffffff', 4.5),
]


def contrast_rgb(fg: tuple[int, int, int], bg: tuple[int, int, int]) -> float:
    def lum(rgb):
        vals = []
        for value in rgb:
            v = value / 255
            vals.append(v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4)
        return 0.2126 * vals[0] + 0.7152 * vals[1] + 0.0722 * vals[2]
    l1, l2 = lum(fg), lum(bg)
    return round((max(l1, l2) + 0.05) / (min(l1, l2) + 0.05), 2)


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        return


DETAILS_JS = r"""(selector) => {
  const scope = document.querySelector(selector);
  if (!scope) return null;
  const parse = c => {
    const m = String(c).match(/rgba?\(([\d.]+),\s*([\d.]+),\s*([\d.]+)(?:,\s*([\d.]+))?\)/);
    return m ? [+m[1], +m[2], +m[3], m[4] === undefined ? 1 : +m[4]] : null;
  };
  const background = el => {
    let node = el;
    while (node) {
      const rgb = parse(getComputedStyle(node).backgroundColor);
      if (rgb && rgb[3] > 0) return rgb.slice(0, 3);
      node = node.parentElement;
    }
    return [255, 255, 255];
  };
  const records = [];
  const detailsList = [...scope.querySelectorAll('details')];
  for (let index = 0; index < detailsList.length; index += 1) {
    const detail = detailsList[index];
    const key = detail.id || `details-${index}`;
    const summary = detail.querySelector('summary');
    const label = summary ? summary.innerText.replace(/\s+/g, ' ').trim().slice(0, 80) : '';
    const elements = [detail, ...detail.querySelectorAll('*')];
    for (const el of elements) {
      const direct = [...el.childNodes].filter(n => n.nodeType === 3).map(n => n.textContent).join('').trim();
      if (!direct) continue;
      if (!detail.open && !el.closest('summary')) continue;
      const rect = el.getBoundingClientRect();
      if (!rect.width || !rect.height) continue;
      const cs = getComputedStyle(el);
      if (cs.visibility === 'hidden' || cs.display === 'none') continue;
      const fg = parse(cs.color);
      if (!fg) continue;
      records.push({detailsKey: key, detailsId: detail.id || '', detailsLabel: label,
                    state: detail.open ? 'open' : 'closed', tag: el.tagName.toLowerCase(),
                    cls: String(el.className || ''), text: direct.slice(0, 80),
                    fg: fg.slice(0, 3), bg: background(el)});
    }
  }
  return records;
}"""

LAYOUT_JS = r"""() => {
  const port = document.querySelector('.portrait');
  const pic = document.querySelector('.portrait picture');
  const img = document.querySelector('.portrait img');
  const link = [...document.querySelectorAll('.faltora-detail a')]
    .find(a => /Alle Projekte ansehen|All projects/.test(a.textContent));
  const logo = document.querySelector('.faltora-detail img[alt="Faltora"]');
  const cs = el => el ? getComputedStyle(el) : null;
  return {
    portrait: port ? {
      radius: cs(port).borderRadius, paddingTop: cs(port).paddingTop,
      paddingRight: cs(port).paddingRight, paddingBottom: cs(port).paddingBottom,
      paddingLeft: cs(port).paddingLeft, backgroundColor: cs(port).backgroundColor,
      overflow: cs(port).overflow,
      pictureRadius: cs(pic) ? cs(pic).borderRadius : null,
      pictureOverflow: cs(pic) ? cs(pic).overflow : null,
      imgRadius: cs(img) ? cs(img).borderRadius : null,
      imgOverflow: cs(img) ? cs(img).overflow : null
    } : null,
    gap: link && logo ? logo.getBoundingClientRect().top - link.getBoundingClientRect().bottom : null,
    linkText: link ? link.textContent.trim() : null
  };
}"""


def check_details_contrast() -> tuple[dict, list[str]]:
    """Measure homepage details contrast, portrait ring and button/logo gap in Chromium."""
    from playwright.sync_api import sync_playwright
    import io
    errors: list[str] = []
    report: dict = {}
    buckets: dict[tuple[str, str], list[dict]] = {
        ('faltora', 'closed'): [], ('faltora', 'open'): [],
        ('all', 'closed'): [], ('all', 'open'): [],
    }
    layout_report: dict = {}
    rgb = lambda c: '#%02x%02x%02x' % tuple(c)
    handler = partial(_QuietHandler, directory=str(ROOT))
    httpd = http.server.ThreadingHTTPServer(('127.0.0.1', 0), handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        with sync_playwright() as pw:
            executable = os.getenv('TEST_CHROME') or ('/usr/bin/google-chrome' if Path('/usr/bin/google-chrome').is_file() else None)
            browser = pw.chromium.launch(executable_path=executable) if executable else pw.chromium.launch()
            page = browser.new_page(viewport={'width': 1366, 'height': 768}, reduced_motion='reduce')
            for lang, path in (('de', '/'), ('en', '/en/')):
                for width, height in ((1366, 768), (390, 844)):
                    page.set_viewport_size({'width': width, 'height': height})
                    page.goto(f'http://127.0.0.1:{httpd.server_address[1]}{path}', wait_until='networkidle')
                    for state in ('closed', 'open'):
                        page.evaluate("""(state) => {
                            document.querySelectorAll('details').forEach(d => { d.open = state === 'open'; });
                        }""", state)
                        page.wait_for_timeout(60)
                        records = page.evaluate(DETAILS_JS, 'body')
                        if not records:
                            errors.append(f'Homepage-Details {lang}@{width}x{height} ({state}): no visible text found')
                            continue
                        keys = set()
                        for record in records:
                            keys.add(record['detailsKey'])
                            ratio = contrast_rgb(tuple(record['fg']), tuple(record['bg']))
                            row = {**record, 'lang': lang, 'viewport': f'{width}x{height}', 'contrast': ratio}
                            buckets[('all', state)].append(row)
                            if record['detailsId'] == 'faltora-studio':
                                buckets[('faltora', state)].append(row)
                            if ratio < 4.5:
                                errors.append(f"Homepage-Details {lang}@{width}x{height} ({state}) "
                                              f"[{record['detailsLabel']}] {record['tag']}.{record['cls']} "
                                              f"{record['text']!r} {ratio}:1 < 4.5:1 "
                                              f"({rgb(record['fg'])} on {rgb(record['bg'])})")
                        if len(keys) != 24:
                            errors.append(f'Homepage-Details {lang}@{width}x{height} ({state}): '
                                          f'expected 24 details, got {len(keys)}')
                    layout = page.evaluate(LAYOUT_JS)
                    profile = f'{lang}@{width}x{height}'
                    if not layout or not layout['portrait']:
                        errors.append(f'Porträt {profile}: .portrait missing')
                        continue
                    p = layout['portrait']
                    radii = {'portrait': p['radius'], 'picture': p['pictureRadius'], 'img': p['imgRadius']}
                    for name, value in radii.items():
                        nums = [float(num) for num in re.findall(r'-?[\d.]+', str(value or ''))]
                        if not nums or all(num == 0 for num in nums):
                            errors.append(f'Porträt {profile}: {name} border-radius is {value!r}')
                    if p['backgroundColor'] != 'rgb(255, 255, 255)':
                        errors.append(f'Porträt {profile}: background is {p["backgroundColor"]}, expected white')
                    if any(p[side] != '7px' for side in ('paddingTop', 'paddingRight', 'paddingBottom', 'paddingLeft')):
                        errors.append(f'Porträt {profile}: padding is not 7px on all sides')
                    if p['overflow'] != 'hidden' or p['pictureOverflow'] != 'hidden' or p['imgOverflow'] != 'hidden':
                        errors.append(f'Porträt {profile}: overflow is not hidden on frame, picture and img')
                    entry = {'borderRadius': radii, 'padding': p['paddingTop'],
                             'backgroundColor': p['backgroundColor'], 'overflow': p['overflow']}
                    try:
                        locator = page.locator('.portrait')
                        locator.scroll_into_view_if_needed()
                        box = locator.bounding_box()
                        from PIL import Image
                        image = Image.open(io.BytesIO(page.screenshot(clip=box))).convert('RGB')
                        w, h = image.size
                        ring = image.getpixel((w // 2, 2))
                        corner = image.getpixel((0, 0))
                        samples = [image.getpixel((w // 2, y)) for y in range(9, min(25, max(10, h // 4)))]
                        ring_ratios = [contrast_rgb(ring, sample) for sample in samples]
                        ring_contrast = round(max(ring_ratios, default=0), 2)
                        if corner == ring:
                            errors.append(f'Porträt {profile}: corner pixel matches ring, corners look rectangular')
                        if ring_contrast < 2.0:
                            errors.append(f'Porträt {profile}: ring contrast to image is {ring_contrast}:1 < 2:1')
                        entry.update({'corner_rgb': list(corner), 'ring_rgb': list(ring),
                                      'ring_contrast': ring_contrast})
                    except Exception as exc:
                        errors.append(f'Porträt {profile}: raster check failed: {exc}')
                    if layout['gap'] is None:
                        errors.append(f'Abstand {profile}: project link or Faltora logo missing')
                    else:
                        gap = round(layout['gap'], 2)
                        entry['gap'] = gap
                        if gap < 16:
                            errors.append(f'Abstand {profile}: project link to Faltora logo is {gap}px < 16px')
                    layout_report[profile] = entry
            browser.close()
    finally:
        httpd.shutdown()
        httpd.server_close()
    def summarize(rows: list[dict]) -> dict:
        return {
            'texts_checked': len(rows),
            'details_checked': len({(row['lang'], row['viewport'], row['detailsKey']) for row in rows}),
            'min_contrast': min((row['contrast'] for row in rows), default=None),
            'min_text': min(rows, key=lambda row: row['contrast'])['text'] if rows else None,
            'min_details': min(rows, key=lambda row: row['contrast'])['detailsLabel'] if rows else None,
        }
    report['closed'] = summarize(buckets[('faltora', 'closed')])
    report['open'] = summarize(buckets[('faltora', 'open')])
    report['homepage_closed'] = summarize(buckets[('all', 'closed')])
    report['homepage_open'] = summarize(buckets[('all', 'open')])
    report['layout'] = layout_report
    for state in ('closed', 'open'):
        if not buckets[('faltora', state)]:
            errors.append(f'Faltora-Kasten ({state}): no visible text found')
    return report, errors


def audit(check_browser: bool = False) -> tuple[dict, list[str], list[dict]]:
    errors: list[str] = []
    table: list[dict] = []
    for label, kind, bfg, bbg, afg, abg, threshold in CONTRAST_PAIRS:
        before = contrast(bfg, bbg)
        after = contrast(afg, abg)
        table.append({'label': label, 'kind': kind, 'before_fg': bfg, 'before_bg': bbg,
                      'before': before, 'after_fg': afg, 'after_bg': abg, 'after': after,
                      'threshold': threshold})
        if before < threshold:
            pass  # documented baseline finding
        if after < threshold:
            errors.append(f'contrast {label}: {after}:1 < {threshold}:1 ({afg} on {abg})')

    focusable = []
    for url in URLS:
        path = file_for(url)
        if not path.is_file():
            errors.append(f'{url}: missing file {path}')
            continue
        root = parse(path)

        def fail(msg):
            errors.append(f'{url}: {msg}')

        # document language
        html = next((n for n in root.walk() if n.tag == 'html'), None)
        lang = html.get('lang') if html else ''
        if lang not in ('de', 'en'):
            fail(f'html lang invalid: {lang!r}')
        for n in root.walk():
            if n.has('lang') and not n.get('lang'):
                fail(f'empty lang on <{n.tag}>')
            if n.tag == 'a' and n.has('hreflang') and not n.has('lang'):
                fail(f'language link without lang: {n.get("href")}')

        ids = {}
        for n in root.walk():
            if n.has('id'):
                if n.get('id') in ids:
                    fail(f'duplicate id {n.get("id")}')
                ids[n.get('id')] = n

        if url in ('/', '/en/'):
            for section_id, expected in (('technologien', 12), ('faq', 6)):
                section = next((n for n in root.walk() if n.tag == 'section' and n.get('id') == section_id), None)
                details_nodes = [n for n in section.walk() if n.tag == 'details'] if section else []
                if len(details_nodes) != expected:
                    fail(f'#{section_id}: expected {expected} details, found {len(details_nodes)}')
                for index, node in enumerate(details_nodes, 1):
                    summary = next((c for c in node.children if getattr(c, 'tag', None) == 'summary'), None)
                    icon = next((svg for svg in (summary.walk() if summary else []) if svg.tag == 'svg'
                                 and svg.get('aria-hidden') == 'true'), None)
                    if not icon:
                        fail(f'#{section_id} summary {index}: missing decorative inline SVG')

        # headings
        headings = [(int(n.tag[1]), n) for n in root.walk() if re.fullmatch(r'h[1-6]', n.tag)]
        h1s = [n for level, n in headings if level == 1]
        if len(h1s) != 1:
            fail(f'expected one h1, found {len(h1s)}')
        prev = None
        for level, node in headings:
            if prev is not None and level > prev + 1:
                fail(f'heading jump h{prev} -> h{level}: {node.text()[:50]}')
            prev = level
        if headings and headings[0][0] != 1:
            fail(f'first heading is not h1: {headings[0][1].text()[:40]}')

        # main + skip link
        mains = [n for n in root.walk() if n.tag == 'main']
        if len(mains) != 1:
            fail(f'expected one main, found {len(mains)}')
        else:
            main = mains[0]
            if main.get('id') != 'main':
                fail('main lacks id=main')
            if main.get('tabindex') != '-1':
                fail('main lacks tabindex=-1')
        focusable = [n for n in root.walk()
                     if (n.tag == 'a' and n.has('href')) or n.tag in ('button', 'input', 'select', 'textarea', 'summary')]
        if not focusable:
            fail('no focusable elements found')
        else:
            first = focusable[0]
            if first.tag != 'a' or 'skip' not in first.get('class').split() or first.get('href') != '#main':
                fail(f'first focusable element is not the skip link: <{first.tag}> {first.get("href")}')
            else:
                skiptext = accessible_name(first)
                if not skiptext:
                    fail('skip link has no accessible name')

        # landmarks, sections, nav labels
        nav_labels = []
        for n in root.walk():
            if n.tag == 'nav':
                name = n.get('aria-label') or (
                    ' '.join(root for root in []) if False else '')
                if not name and n.get('aria-labelledby'):
                    target = ids.get(n.get('aria-labelledby'))
                    name = target.text() if target else ''
                if not norm(name):
                    fail(f'<nav> without accessible name near {n.text()[:40]}')
                else:
                    nav_labels.append(norm(name))
        if len(nav_labels) != len(set(nav_labels)) and len(nav_labels) > 1:
            # On legal/news pages footer nav labels repeat only once; duplicates can confuse landmarks.
            from collections import Counter
            dup = [k for k, v in Counter(nav_labels).items() if v > 1]
            if dup:
                fail(f'duplicate nav labels: {dup}')
        for n in root.walk():
            if n.tag == 'section':
                named = bool(norm(n.get('aria-label')))
                if n.get('aria-labelledby') and ids.get(n.get('aria-labelledby')):
                    named = True
                if not named and not any(re.fullmatch(r'h[1-6]', c.tag) for c in n.walk() if c is not n):
                    fail(f'<section> without heading or accessible name: {n.get("id") or n.get("class")}')

        # forms and controls
        for n in root.walk():
            if n.tag == 'form' or n.get('role') == 'search':
                name_ok = bool(norm(n.get('aria-label')))
                if n.get('aria-labelledby') and ids.get(n.get('aria-labelledby')):
                    name_ok = True
                if not name_ok:
                    fail(f'<{n.tag}> filter/form without accessible name')
        labels = []
        for n in root.walk():
            if n.tag == 'label':
                target_ids = n.get('for')
                controls = [c for c in n.walk() if c is not n and c.tag in ('input', 'select', 'textarea')]
                labels.append({'for': target_ids, 'text': n.text(), 'controls': controls})
        for n in root.walk():
            if n.tag not in ('input', 'select', 'textarea'):
                continue
            if n.tag == 'input' and n.get('type') in ('hidden', 'submit', 'reset', 'button', 'image'):
                # submit/button controls still need names; hidden inputs do not
                if n.get('type') == 'hidden':
                    continue
            labelled = bool(norm(n.get('aria-label'))) or bool(n.get('aria-labelledby') and ids.get(n.get('aria-labelledby')))
            if not labelled:
                for lab in labels:
                    if lab['for'] == n.get('id') and norm(lab['text']):
                        labelled = True
                        break
                    if any(c is n for c in lab['controls']) and norm(lab['text']):
                        labelled = True
                        break
            if not labelled:
                fail(f'<{n.tag} id={n.get("id")!r} name={n.get("name")!r}> has no visible label/accessible name')

        # links, buttons, names
        generic = {'hier', 'here', 'click here', 'mehr', 'more', 'weiterlesen', 'read more'}
        for n in root.walk():
            if n.tag in ('a', 'button'):
                name = accessible_name(n)
                if n.get('aria-labelledby') and ids.get(n.get('aria-labelledby')):
                    name = name or ids.get(n.get('aria-labelledby')).text()
                if not norm(name):
                    fail(f'<{n.tag}> without accessible name: class={n.get("class")!r} href={n.get("href")!r}')
                elif n.tag == 'a' and norm(name).lower() in generic:
                    fail(f'link text too generic: {name!r}')

        # images and fixed dimensions
        for n in root.walk():
            if n.tag == 'img':
                if not n.has('alt'):
                    fail(f'img without alt: {n.get("src")}')
                else:
                    alt = n.get('alt').strip()
                    if not alt and n.get('aria-hidden') != 'true' and n.get('role') != 'presentation':
                        fail(f'empty alt on non-decorative image: {n.get("src")}')
                    if alt and re.fullmatch(r'(image|bild|foto|photo|grafik)', alt, re.I):
                        fail(f'non-descriptive alt: {alt!r}')
                    if alt and re.search(r'\.(png|jpe?g|webp|gif|svg)(\?|$)', alt, re.I):
                        fail(f'alt looks like filename: {alt!r}')
                if not (n.get('width', '').isdigit() and n.get('height', '').isdigit() and int(n.get('width')) > 0 and int(n.get('height')) > 0):
                    fail(f'img without fixed width/height: {n.get("src")}')
            if n.tag == 'svg':
                if n.get('aria-hidden') != 'true' and not n.get('role') == 'presentation' and not n.has('aria-label') and not any(c.tag == 'title' for c in n.walk()):
                    fail(f'inline svg without aria-hidden/label: {str(n.attrs)[:80]}')

        # tables
        for n in root.walk():
            if n.tag == 'table':
                ths = [c for c in n.walk() if c.tag == 'th' and c.has('scope')]
                if not ths:
                    fail('table without header cells (th scope)')

        # aria references
        for attr in ('aria-controls', 'aria-describedby', 'aria-labelledby'):
            for n in root.walk():
                val = norm(n.get(attr))
                for ref in val.split():
                    if ref not in ids:
                        fail(f'{attr} references missing id {ref!r} on <{n.tag}>')

        # current page marker
        if not any(n.has('aria-current') for n in root.walk()):
            fail('no aria-current page marker found')

        # sections should have meaningful heading content, not blank names
        if not root.text():
            fail('empty document text')

    # CSS/JS supporting checks
    css = {
        'night': (ROOT / 'assets/night.css').read_text(),
        'breeze': (ROOT / 'assets/breeze.css').read_text(),
        'news': (ROOT / 'assets/news.css').read_text(),
        'changelog': (ROOT / 'assets/changelog.css').read_text(),
        'catalog': (ROOT / 'assets/projects-catalog.css').read_text(),
        'projects': (ROOT / 'assets/projects.css').read_text(),
        'footer': (ROOT / 'assets/footer-links.css').read_text(),
        'recht': (ROOT / 'recht.css').read_text(),
        'search': (ROOT / 'assets/search.css').read_text(),
    }
    js = {
        'portfolio': (ROOT / 'assets/portfolio.js').read_text(),
        'news': (ROOT / 'assets/news.js').read_text(),
        'changelog': (ROOT / 'assets/changelog.js').read_text(),
        'catalog': (ROOT / 'assets/projects-catalog.js').read_text(),
        'night': (ROOT / 'assets/night.js').read_text(),
        'gallery': (ROOT / 'assets/studio-gallery.js').read_text(),
        'search': (ROOT / 'assets/search.js').read_text(),
    }
    for name in ('night', 'news', 'changelog', 'catalog', 'projects', 'footer', 'recht', 'search'):
        if ':focus-visible' not in css[name] and 'skip:focus' not in css[name]:
            errors.append(f'CSS {name}: no focus-visible/skip focus rule')
    if not re.search(r'\.site-footer a:focus-visible\s*\{[^}]*outline:\s*3px', css['footer']):
        errors.append('CSS footer: footer links need 3px focus outline')
    if not re.search(r'\.skip:focus\s*\{[^}]*outline:\s*3px', css['footer']):
        errors.append('CSS footer: skip link needs 3px focus outline')
    if not re.search(r'outline:\s*3px', css['recht']):
        errors.append('CSS recht: legal pages need 3px focus outline')
    for name in ('news', 'changelog', 'catalog', 'search'):
        if 'outline: 3px' not in css[name] and 'outline:3px' not in css[name]:
            errors.append(f'CSS {name}: missing 3px focus outline')
    for name in ('night', 'footer'):
        if 'outline: 3px' not in css[name] and 'outline:3px' not in css[name]:
            errors.append(f'CSS {name}: missing 3px focus outline')
    if 'min-height: 44px' not in css['footer']:
        errors.append('CSS footer: missing 44px target sizes')
    for name in ('news', 'breeze', 'recht', 'projects', 'search'):
        if 'min-height: 44px' not in css[name] and 'min-width: 44px' not in css[name]:
            errors.append(f'CSS {name}: missing 44px target sizes')
    if 'prefers-reduced-motion: reduce' not in css['footer']:
        errors.append('CSS footer: missing global prefers-reduced-motion rule')
    if re.search(r'infinite', '\n'.join(css.values())):
        errors.append('CSS contains an infinite animation')
    nythara = (ROOT / 'Nythara/index.html').read_text()
    if 'min-height:44px' not in nythara:
        errors.append('Nythara: missing 44px link target sizing')
    for name in ('portfolio', 'news', 'changelog', 'catalog', 'night', 'gallery', 'search'):
        if 'Escape' not in js[name]:
            errors.append(f'JS {name}: missing Escape handling')
    if 'prefers-reduced-motion' not in js['gallery']:
        errors.append('JS gallery: missing reduced-motion check')

    details_report = {}
    if check_browser:
        details_report, details_errors = check_details_contrast()
        errors.extend(details_errors)
    summary = {
        'pages_checked': len(URLS),
        'contrast_pairs': len(table),
        'contrast_failures_after': sum(1 for row in table if row['after'] < row['threshold']),
        'contrast_failures_before': sum(1 for row in table if row['before'] < row['threshold']),
        'faltora_details_closed': details_report.get('closed'),
        'faltora_details_open': details_report.get('open'),
        'homepage_details_closed': details_report.get('homepage_closed'),
        'homepage_details_open': details_report.get('homepage_open'),
        'portrait_and_gap': details_report.get('layout'),
        'findings': len(errors),
    }
    return summary, errors, table


def main() -> int:
    summary, errors, table = audit(check_browser=True)
    print(json.dumps(summary, indent=2))
    if errors:
        print('\n'.join(errors))
        print('Barrierefreiheits-Prüfung fehlgeschlagen.')
        return 1
    print('Barrierefreiheits-Prüfung bestanden (statisch).')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
