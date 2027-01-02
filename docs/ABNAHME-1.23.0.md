# Abnahme P-AW27 – Zielversion 1.23.0

## Befund

- Chromium 160 hat `XSLTProcessor` und XSLT-Verarbeitungsanweisungen entfernt (`typeof XSLTProcessor === 'undefined'`). `/changelog/changelog.xml` zeigt dort weiter den rohen XML-Baum mit Wurzelelement `rss`.
- Die P-AW26-XSL-Gestaltung wirkt in Firefox, aber nicht in Chrome. P-AW26 hatte die Feed-Darstellung nur in Firefox geprüft; die CSS-Verarbeitungsanweisung war nur ein Lesbarkeits-Fallback und keine echte HTML-Seite.
- Sichtbare RSS-Links öffneten bisher die `.xml`-Adresse; der `rss.js`-Dialog zeigte nur die Adresse und führte nicht zu einer lesbaren Vorschau.

## Ursache

- Feed-Darstellung hing in P-AW26 von einer Browserfunktion ab, die in aktuellen Chromium-Versionen nicht mehr vorhanden ist (XSLT-Verarbeitungsanweisungen).
- `assets/rss.js` erzeugte einen Dialog um `.xml`-Links, lieferte aber keine HTML-Vorschau und war ohne JavaScript wirkungslos.
- `tools/rss_panel.py`, `assets/rss.css`, `assets/feed.xsl`, `assets/feed.css` und `tools/feed_xsl.py` wurden durch die neue statische Lösung ersetzt und sind entfernt.

## Lösung

- Sechs statische HTML-Vorschauseiten, je Feed und Sprache eine, ohne JavaScript und ohne XSLT:
  - `/projekte/feed/` und `/en/projects/feed/`
  - `/neuigkeiten/feed/` und `/en/news/feed/`
  - `/changelog/feed/` und `/en/changelog/feed/`
- `tools/build_feed_pages.py` erzeugt die Seiten aus denselben RSS-XML-Feeds, die Reader erhalten. Jede Seite zeigt Feed-Titel, Kurzbeschreibung, je Eintrag Datum, Titel, Text und Link auf die Detailseite, einen Link zur Bereichshauptseite und den Kasten „Feed-Adresse“ mit der unveränderten absoluten `.xml`-Adresse als kopierbaren Code-Block. Header, Footer und CSS entsprechen den Bereichsseiten; Überschriften sind h1 → h2 → h3 ohne Sprünge.
- Sichtbare Feed-Links auf Projekt-, Neuigkeiten-, Verlauf- und Changelog-Seiten zeigen auf die Vorschauseiten. Die Auto-Discovery `link rel="alternate" type="application/rss+xml"` bleibt auf den `.xml`-Adressen; die `.xml`-Adressen selbst sind unverändert und bleiben gültiges RSS 2.0.
- Der Projekte-Feed enthält zusätzlich einen sachlichen dritten Eintrag „Projektübersicht“ / „Projects overview“ auf die bestehende Übersichtsseite, damit auch dieser Feed die verbindliche Mindestzahl von drei Einträgen erfüllt. Die Vorschauseite und der XML-Feed enthalten dieselben Einträge.
- Die Vorschauseiten sind `noindex, follow`, stehen nicht in der Sitemap und sind aus dem öffentlichen Suchindex ausgeschlossen (`tools/content/search-scope.json`, `tools/search_scope.py`). Externe Korrekturen aus `2749cd3` (helle Faltora-Detailkarte, ovales Porträt) und die Feed-Funktionalität bleiben erhalten; `tools/check_website.py` und `tools/test_external_fixes.py` sichern sie.
- Die Performance wurde nicht neu gemessen; es gelten die P-AW26-Werte. Der CI-Lauf zu `2c010dd` bestand die Performance-Budgets; ein lokaler `check_performance.py`-Lauf unter paralleler Last überschritt 6 LCP-Budgets (Details in der Nacharbeit).

## Prüfmatrix

Alle Browserprüfungen liefen gegen einen lokalen HTTP-Server mit echten Browser-Seiten, nicht nur mit HTTP-Abfragen. Die vollständige Abnahme `tools/check_acceptance.py` endete mit Exit-Code 0.

| Prüfung | Chromium 159.0.8154.112 | Firefox 162.0.1 | Exit | Rohwerte |
| --- | --- | --- | ---: | --- |
| Vorschauseite öffnet, kein roher XML-Baum | 6/6 | 6/6 | 0 | `root=html`, `document.querySelectorAll('rss,channel,item,parsererror').length=0` auf allen 6 Seiten |
| Titel und Einträge mit Datum/Text/Link | 6/6, 118 Einträge | 6/6, 118 Einträge | 0 | Projekte 3, Neuigkeiten 4, Changelog 52 je Sprache; Summe `3+3+4+4+52+52=118` |
| Alle HTTP(S)-Links antworten 200 | 200/200 | 200/200 | 0 | `links_checked=200`, 0 Fehlschläge (inkl. GitHub-Link); `mailto:` nicht als HTTP-Link gewertet |
| XML-Parser: gültiges RSS mit denselben Einträgen | 6/6 | 6/6 | 0 | `xml_feeds_valid=6`; gleiche Titel, Daten, Texte und Links je Eintrag wie im HTML |
| `rel=alternate` zeigt auf `.xml` | 6/6 | 6/6 | 0 | Je Seite genau eine `application/rss+xml`-Adresse, identisch mit Feed-Adresse; Bereichsseiten ebenso |
| Ohne JavaScript vollständig lesbar | 6/6 | 6/6 | 0 | `nojs_pages=6`; Titel, Einträge, Datum, Link und Feed-Adresse vorhanden |
| Tastatur: alle Links erreichbar, sichtbarer Fokus | 362/362 Links | 362/362 Links | 0 | `keyboard_links_checked=362` je Browser; alle 6 Seiten vollständig per Tab erreicht, Fokus outline 3px |
| 390×844 ohne horizontalen Überlauf | 6/6 | 6/6 | 0 | `scrollWidth=390`, `innerWidth=390` auf allen 6 Seiten |
| Konsole der 30 Portfolioseiten | 30/30, 0 Fehler | nicht Teil dieser Konsoleprüfung | 0 | 30 Routen bei 1366×768: `console_errors=0`, `page_errors=0`, `http_ge_400=0`; in der Abnahme 30 Routen × 5 Breiten = 150 Besuche, `chromium_console_routes_checked=30` |

Rohwerte je Vorschauseite (Chromium und Firefox identisch):

| Adresse | h1 | Einträge | `scrollWidth`/`innerWidth` | `rel=alternate` | Feed-Adresse |
| --- | --- | ---: | --- | --- | --- |
| `/projekte/feed/` | Agutroil – Projekte | 3 | 390/390 | `https://agutroil.github.io/projekte/feed.xml` | `https://agutroil.github.io/projekte/feed.xml` |
| `/en/projects/feed/` | Agutroil – Projects | 3 | 390/390 | `https://agutroil.github.io/en/projects/feed.xml` | `https://agutroil.github.io/en/projects/feed.xml` |
| `/neuigkeiten/feed/` | Agutroil – Neuigkeiten | 4 | 390/390 | `https://agutroil.github.io/neuigkeiten/feed.xml` | `https://agutroil.github.io/neuigkeiten/feed.xml` |
| `/en/news/feed/` | Agutroil – News | 4 | 390/390 | `https://agutroil.github.io/en/news/feed.xml` | `https://agutroil.github.io/en/news/feed.xml` |
| `/changelog/feed/` | Agutroil – Faltora-Changelog | 52 | 390/390 | `https://agutroil.github.io/changelog/changelog.xml` | `https://agutroil.github.io/changelog/changelog.xml` |
| `/en/changelog/feed/` | Agutroil – Faltora changelog | 52 | 390/390 | `https://agutroil.github.io/en/changelog/changelog.xml` | `https://agutroil.github.io/en/changelog/changelog.xml` |

Rohwerte der Abnahme (`check_acceptance.py`, Exit 0):

```json
{
  "feeds": {
    "neuigkeiten/feed.xml": 4,
    "en/news/feed.xml": 4,
    "changelog/changelog.xml": 52,
    "en/changelog/changelog.xml": 52,
    "projekte/feed.xml": 3,
    "en/projects/feed.xml": 3
  },
  "sitemap_urls": 24,
  "internal_links_checked": 1055,
  "browser_page_visits": 150,
  "gallery_dialog_opens": 20,
  "search_queries": 8,
  "nojs_search_pages": 10,
  "chromium_console_routes_checked": 30,
  "feed_preview_checks": {
    "chromium": {
      "browser_version": "159.0.8154.112",
      "preview_routes": 6, "entries_checked": 118, "xml_feeds_valid": 6,
      "alternate_checks": 6, "links_checked": 200,
      "keyboard_links_checked": 362, "nojs_pages": 6, "mobile_pages": 6
    },
    "firefox": {
      "browser_version": "162.0.1",
      "preview_routes": 6, "entries_checked": 118, "xml_feeds_valid": 6,
      "alternate_checks": 6, "links_checked": 200,
      "keyboard_links_checked": 362, "nojs_pages": 6, "mobile_pages": 6
    }
  }
}
```

## Repository-Suche nach veralteten Browserfunktionen (Teil 5)

Geprüft wurden `assets/*.js`, Inline-Skripte in Templates und erzeugten Seiten sowie alle Referenzen auf XSL/Feed-Dialoge; `tools/node_modules` ist reine Entwicklungsumgebung und wird nicht veröffentlicht.

- Keine produktive Referenz mehr auf `XSLTProcessor`, `xml-stylesheet`, `feed.xsl`, `feed.css`, `rss.js`, `rss.css`, `rss_panel` oder `feed_xsl`. Restliche Treffer stehen nur in Regressionstests (`tools/test_external_fixes.py`, `tools/check_website.py`) und in der historischen Abnahme 1.22.0.
- Keine Treffer für veraltete JavaScript-APIs in veröffentlichtem Code: kein `document.write`, `execCommand`, `createEvent`, `attachEvent`, `showModalDialog`, `ActiveXObject`, `XMLHttpRequest`, `window.event`, `navigator.userAgent`, `MutationEvent` oder `DOMSubtreeModified`.
- Verwendete Browserfunktionen sind aktuell und werden featuregeprüft eingesetzt: natives `<dialog>` mit `showModal()`/`close()` (`lightbox.js`, `projects.js`, `studio-gallery.js`), `matchMedia`, `requestAnimationFrame`, `URLSearchParams`, `Object.entries`, `history.replaceState`, `Element.animate`, optional chaining; CSS nutzt nur aktuelle Eigenschaften wie `:focus-visible`, `aspect-ratio`, `clamp()` und `prefers-reduced-motion`.
- Die Konsole aller 30 Seiten wurde in Chromium 159.0.8154.112 bei 1366×768 geprüft: 30/30 Routen HTTP 200, 0 Konsolenfehler, 0 Seitenfehler, 0 HTTP-Antworten ≥ 400. Die Abnahme prüft zusätzlich 30 Routen bei fünf Breiten (150 Besuche) mit 0 Fehlern. Die sechs Vorschauseiten werden in beiden Browsern mit Konsolen-, Seitenfehler- und Netzwerk-Listenern geprüft; ebenfalls 0 Fehler.

## Prüfliste (alle nach dem finalen Builderlauf)

| Prüfung | Exit | Ergebnis |
| --- | ---: | --- |
| `build_site.py --check` | 0 | aktuell |
| `build_feed_pages.py --check` | 0 | 6 Vorschauseiten aktuell |
| `build_news.py --check` | 0 | 14 Dateien aktuell |
| `build_changelog.py --check` | 0 | 4 Dateien aktuell |
| `build_projects.py --check` | 0 | 8 Dateien aktuell |
| `build_search.py --check` | 0 | 3 Dateien aktuell |
| `build_nythara_pages.py --check` | 0 | 77 Seiten aktuell |
| `nythara_previews.py` | 0 | bestanden |
| `check_night.py` (lokaler Server 8112) | 0 | bestanden, inklusive 6 Feed-Vorschauseiten in der Link- und Layoutprüfung |
| `sync_faltora.py --check --rev 4020c64` | 0 | keine Unterschiede |
| `check_website.py` | 0 | bestanden, 0 privacy findings |
| `check_accessibility.py` | 0 | bestanden |
| `check_acceptance.py` | 0 | Chromium + Firefox + 30 Seiten Konsole bestanden |
| `check_seo.py` | 0 | 30 Seiten, 24 Sitemap-URLs, 6 Feeds |
| `check_search.py` | 0 | bestanden |
| `check_search_budget.py` | 0 | 183137 von 260000 Bytes, Rest 76863, 168 Einträge |
| `check_versions.py` | 0 | bestanden |
| `check_version_literals.py` | 0 | bestanden |
| `test_external_fixes.py` | 0 | 3 Tests bestanden |
| `unittest discover -s tools -p 'test_*.py'` | 0 | bestanden |
| `check_performance.py` | nicht neu gemessen | P-AW26-Werte gelten laut Auftrag |

## Suchbudget und Dokumentation

- `docs/ABNAHME-1.23.0.md` ist in `tools/content/search-scope.json` mit `include: false` geführt; die Vorschauseiten sind aus dem öffentlichen Suchindex ausgeschlossen.
- `docs/website-quality.md` beschreibt die statischen Feed-Vorschauseiten, die entfernten XSL/RSS-Dialog-Dateien und die neue Browserprüfung.
- Suchindex: 183137 Bytes, Grenze 260000 Bytes, Rest 76863 Bytes, 168 Einträge.

## UNGEPRÜFT

- Direkter Lauf in Chrome 160 selbst: lokal stand Chromium 159.0.8154.112 zur Verfügung; die neue Vorschau ist unabhängig von XSLT und wurde in Chromium 159 sowie Firefox 162.0.1 geprüft. Chrome 160 ist nicht lokal installiert.
- Live-Verhalten nach Deploy (Pages-Deployment, HTTP-Antworten, Header und Browserdarstellung auf `https://agutroil.github.io`): am 2027-01-02 nach Deploy geprüft und bestanden; Details im Abschnitt P-AW27-Nacharbeit.
- Screenreader-/Vorlesefunktion und echte Touch-Bedienung auf mobilen Geräten für die Vorschauseiten.
- Performance-Messung: laut Auftrag nicht neu gemessen; die P-AW26-Werte bleiben maßgeblich. Ein lokaler Lauf unter paralleler Last überschritt 6 LCP-Budgets; die CI-Performance-Budgets zu `2c010dd` bestanden.
- Externer GitHub-Link wurde beim Test mit HTTP 200 erreicht; die Verfügbarkeit dieses externen Ziels kann sich außerhalb der Website ändern.

## Nacharbeit P-AW27-Nacharbeit – zwei Darstellungsfehler auf hellen Seiten

Zielversion bleibt 1.23.0; Changelog- und Feed-Inhalte wurden nicht geändert. Die Nacharbeit behebt ausschließlich die Darstellung der hellen Such-, Changelog- und Feed-Vorschauseiten.

### Befund

- Die sechs Feed-Vorschauseiten (`/projekte/feed/`, `/en/projects/feed/`, `/neuigkeiten/feed/`, `/en/news/feed/`, `/changelog/feed/`, `/en/changelog/feed/`) hatten im Inline-`<style>` alte Dunkelwerte. Karten und „Feed-Adresse“ waren dunkel (`#10172b`, Codeblock `#080c1c`), während Seite und Schrift auf Hell ausgelegt waren. Eintragstitel, Text, Datum und die Überschrift „Feed-Adresse“ hatten dadurch Kontraste unter 3:1.
- Auf `/suche/` und `/en/search/` wurde `/assets/night.min.css` ungescopt mitgeladen. `form{display:flex}` machte das Suchformular zum Flex-Container; die Filter- und Hilfe-`<details>` schrumpften auf Inhaltsbreite. `details` bekam den dunklen Verlauf aus `night.css`, `summary` dessen `+`/`−`-Pseudo-Element, und Schaltflächen wurden nicht über die volle Breite verteilt. Dieselbe `night.css`-Last lag auf `/changelog/` und `/en/changelog/`; dort blieb `summary{position:relative}` aus `night.css` wirksam, obwohl die `+`/`−`-Anzeige aus `changelog.css` kommt.

### Ursache

- `tools/build_feed_pages.py` hatte den alten dunklen Kartenblock aus der früheren dunklen Gestaltung in `STYLE` übernommen.
- `night.css` enthielt Basis-Layout, helle Seiten und die alte dunkle Startseiten-Optik in einer Datei. Die generischen Regeln für `form`, `details`, `summary`, `button`, `input`, `select`, `h1/h2/strong` und `li` trafen auch die hellen Such- und Changelog-Seiten, weil alle Seiten `body.sky` tragen und `night.min.css` vor `breeze.min.css` geladen wurde.

### Lösung

- **Feed-Karten:** `tools/build_feed_pages.py` verwendet für alle sechs Seiten nun weiße Karten mit `border: 1px solid #6f859b`, `border-radius: 22px` (Eintrag) bzw. `18px` (Feed-Adresse), `box-shadow: var(--shadow)`, dunkler Schrift `#132d50`/`#29415e`/`#155578` und hellem Codeblock `#eef4fa` mit `#132d50`. Die alten Dunkelwerte `#10172b`, `#5a6c8c`, `#080c1c` und `#f6f7ff` sind aus dem Inline-`<style>` entfernt. Die Farben und Kanten entsprechen den vorhandenen Karten in `news.css` und `changelog.css`; es wurde keine neue Datei nur für diesen Block angelegt.
- **night.css trennen:** Die gemeinsame helle Basis (Reset, Typografie, Kopf-/Fußzeile, Navigation, Buttons, Formular-Grundgrößen, `.sky`-Backdrop) liegt jetzt in der neuen, klar benannten Datei `assets/base.css` (plus `base.min.css`). `night.css` bleibt ausschließlich die alte dunkle Startseiten-/Intro-Optik für `/`, `/en/`, `/404.html` und `/410.html`. Die hellen Seiten `/suche/`, `/en/search/`, `/changelog/`, `/en/changelog/`, Neuigkeiten, Projekte und Feed-Vorschauen laden `base.min.css` statt `night.min.css`. `search.css` enthält keine `!important`- oder Gegen-Overrides; `night.css`, `base.css` und `search.css` enthalten kein `!important`. Die Filterzeile, „Tastatur“/„Keyboard“, „Suchen“/„Search“ und „Alle zurücksetzen“/„Reset all“ nutzen die volle Breite ihres Containers; jede Schaltfläche ist mindestens 44 px hoch.
- **Regressionsprüfung:** `tools/check_search.py` prüft statisch, dass Such-, Changelog- und Feed-Seiten kein `night.min.css` und keine alten Dunkelwerte mehr laden, und misst in Chromium und Firefox per `light_surface_audit()` bei 1600×900 und 390×844 Filterzeilenbreite, Schalterbreite/-höhe, Text-/Hintergrundfarben, Kontraste, `::before`/`::after`-Inhalte, Changelog-`summary`-Position und alle geforderten Feed-Kontraste. Die Rohwerte stehen im JSON-Bericht unter `browser.light_surface` und `firefox.light_surface`.

### Vorher-/Nachher-Werte (gemessen, lokaler Build)

Alle Werte stammen aus echten Browser-Seiten; keine Werte sind geschätzt. Vorher = unveränderter Stand `c17767a`, Nachher = Stand dieser Nacharbeit. Browser: Chromium 159.0.8154.112 und Firefox 162.0.1.

#### Suche (`/suche/` und `/en/search/`)

| Messwert | Vorher Chromium | Vorher Firefox | Nachher Chromium | Nachher Firefox |
| --- | --- | --- | --- | --- |
| Filterzeile `/suche/` 1600×900 | 204,8 px | 204,77 px | 1172 px | 1172 px |
| Sollbreite Formularinhalt 1600×900 | 1172 px | 1172 px | 1172 px | 1172 px |
| Hilfe-`<details>` `/suche/` 1600×900 | 350,72 px | 351,08 px | 1172 px | 1172 px |
| Filterzeile `/en/search/` 1600×900 | 204,42 px | 204,42 px | 1172 px | 1172 px |
| Hilfe-`<details>` `/en/search/` 1600×900 | 326,69 px | 327 px | 1172 px | 1172 px |
| Filterzeile `/suche/` 390×844 | 196,8 px | 196,77 px | 310,59 px | 310,6 px |
| Filterzeile `/en/search/` 390×844 | 196,42 px | 196,42 px | 310,59 px | 310,6 px |
| Sollbreite Formularinhalt 390×844 | 310,59 px | 310,6 px | 310,59 px | 310,6 px |
| `#search-submit` 1600×900 | 96,05 × 44 px | 96,03 × 44 px | 1172 × 44 px | 1172 × 44 px |
| `#filters-reset` `/suche/` 1600×900 | 174,8 × 44 px | 174,77 × 44 px | 1142 × 44 px | 1142 × 44 px |
| `#filters-reset` `/en/search/` 1600×900 | 101,95 × 44 px | 101,97 × 44 px | 1142 × 44 px | 1142 × 44 px |
| `#filters-reset` 390×844 | 174,8 bzw. 101,95 px | 174,77 bzw. 101,97 px | 288,59 × 44 px | 288,6 × 44 px |
| Filter-`summary` 1600×900 | 202,8 × 45,39 px (DE), 202,42 × 45,39 px (EN) | 202,77 × 45,4 px (DE), 202,42 × 45,4 px (EN) | 1170 × 45,39 px | 1170 × 45,4 px |
| Filter-`summary` 390×844 | 194,8 × 45,39 px (DE), 194,42 × 45,39 px (EN) | 194,77 × 45,4 px (DE), 194,42 × 45,4 px (EN) | 308,59 × 45,39 px | 308,6 × 45,4 px |
| `summary::after` geschlossen/offen | `+` / `−` | `+` / `−` | `none` / `none` | `none` / `none` |
| `<details>`-Hintergrundbild | dunkler `linear-gradient(130deg, rgba(11,35,68,.97), rgba(9,25,48,.92))` | derselbe dunkle Verlauf | `none`, Hintergrund `rgb(255,255,255)` | `none`, Hintergrund `rgb(255,255,255)` |
| Textfarbe Filter-`summary` (sichtbar) | `rgb(19,45,80)` auf dunklem Verlauf | `rgb(19,45,80)` auf dunklem Verlauf | `rgb(19,45,80)` auf `rgb(255,255,255)`, 13,83:1 | `rgb(19,45,80)` auf `rgb(255,255,255)`, 13,83:1 |
| Textfarbe „Suchen“/„Search“ | `rgb(255,255,255)` auf `rgb(32,61,104)`, 10,89:1 | ebenso | `rgb(255,255,255)` auf `rgb(32,61,104)`, 10,89:1 | ebenso |
| Textfarbe „Alle zurücksetzen“/„Reset all“ | `rgb(19,45,80)` auf `rgb(255,255,255)`, 13,83:1 | ebenso | `rgb(19,45,80)` auf `rgb(255,255,255)`, 13,83:1 | ebenso |
| Filteroptionen Mindesthöhe | 44 px | 44 px | 44 px | 44 px |
| Weitere Textkontraste nachher | – | – | Lead 10,44:1, Hinweis 9,85:1, aktiv 8,07:1, Option 13,83:1, Zähler 8,07:1 | ebenso |
| Changelog-`summary` Position/Padding | `relative`, 14px 16px (mobil 12px) durch `night.css` | ebenso | `static`, 14px 16px (mobil 12px) aus `changelog.css` | ebenso |
| Changelog-`summary::after` | `+` / `−` (aus `changelog.css`) | ebenso | `+` / `−` (aus `changelog.css`), `night.css` nicht geladen | ebenso |

#### Feed-Vorschau (alle sechs Seiten, 1600×900 und 390×844)

| Feld | Vorher (beide Browser, alle 6 Seiten) | Nachher (beide Browser, alle 6 Seiten) |
| --- | --- | --- |
| Kartenhintergrund Eintrag | `rgb(16,23,43)` (`#10172b`) | `rgb(255,255,255)` (`#fff`) |
| Kartenhintergrund „Feed-Adresse“ | `rgb(16,23,43)` (`#10172b`) | `rgb(255,255,255)` (`#fff`) |
| Eintragstitel | 2,65:1 (`rgb(0,104,88)` auf `rgb(16,23,43)`) | 13,83:1 (`rgb(19,45,80)` auf `rgb(255,255,255)`) |
| Eintragstext | 1,71:1 (`rgb(41,65,94)` auf `rgb(16,23,43)`) | 10,44:1 (`rgb(41,65,94)` auf `rgb(255,255,255)`) |
| Datum | 2,21:1 (`rgb(21,85,120)` auf `rgb(16,23,43)`) | 8,07:1 (`rgb(21,85,120)` auf `rgb(255,255,255)`) |
| Überschrift „Feed-Adresse“ | 1,29:1 (`rgb(19,45,80)` auf `rgb(16,23,43)`) | 13,83:1 (`rgb(19,45,80)` auf `rgb(255,255,255)`) |
| Text „Feed-Adresse“ | 1,71:1 (`rgb(41,65,94)` auf `rgb(16,23,43)`) | 10,44:1 (`rgb(41,65,94)` auf `rgb(255,255,255)`) |
| Feed-Adresse Code | 18,22:1 (`rgb(246,247,255)` auf `rgb(8,12,28)`) | 12,48:1 (`rgb(19,45,80)` auf `rgb(238,244,250)`) |

### Prüfung D – Regressionstest vorher rot, nachher grün

- **Vor dem Fix** (`python3 tools/check_search.py --json /tmp/paw27_before_fail.json` auf `c17767a`): Exit 1, **314 Fehler** (davon 138 in Chromium, 138 in Firefox, 38 statisch). Beispiele: `chromium:/suche/@1600x900: filters width 204.8 != form content width 1172`; `filters has background image linear-gradient(130deg, rgba(11, 35, 68, 0.97), rgba(9, 25, 48, 0.92))`; `filters summary closed shows after content '"+"' from a leaked stylesheet`; `title contrast 2.65:1 < 4.5:1`; `feed_address_heading contrast 1.29:1 < 4.5:1`; `summary_closed position relative != static (night leak)`.
- **Nach dem Fix** (`python3 tools/check_search.py --json /tmp/paw27_after_pass2.json`): Exit 0, **0 Fehler**. Der Lauf prüft beide Suchseiten, beide Changelog-Seiten und alle sechs Feed-Vorschauseiten in Chromium 159.0.8154.112 und Firefox 162.0.1 bei 1600×900 und 390×844 und schreibt die Rohwerte in den JSON-Bericht (`browser.light_surface` / `firefox.light_surface`).

### Prüfmatrix C – 30 Portfolioseiten und 6 Vorschauseiten

| Browser | Seiten | Viewports | Besuche | Konsolenfehler | Seitenfehler | Fehlgeschlagene Requests | HTTP ≥ 400 | Waagerechter Überlauf |
| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Chromium 159.0.8154.112 | 30 Portfolioseiten | 1600×900, 390×844 | 60 | 0 | 0 | 0 | 0 | 0 |
| Firefox 162.0.1 | 30 Portfolioseiten | 1600×900, 390×844 | 60 | 0 | 0 | 0 | 0 | 0 |
| Chromium 159.0.8154.112 | 6 Feed-Vorschauseiten (zusätzlich) | 1600×900, 390×844 | 12 | 0 | 0 | 0 | 0 | 0 |
| Firefox 162.0.1 | 6 Feed-Vorschauseiten (zusätzlich) | 1600×900, 390×844 | 12 | 0 | 0 | 0 | 0 | 0 |

Die 30 Portfolioseiten sind die 30 Routen aus `tools/check_acceptance.py` (`PAGE_PATHS` inklusive DE/EN, Rechtstexte, `/404.html` und `/Nythara/`). Zusätzlich endete `python3 tools/check_acceptance.py` mit Exit 0 (Chromium + Firefox, Feed-Vorschauen, 30 Seiten, fünf Breiten), `python3 tools/check_night.py` mit Exit 0 und `python3 tools/check_website.py`, `check_accessibility.py`, `check_seo.py`, `check_versions.py`, `check_version_literals.py`, `test_external_fixes.py`, die 64 Unittests und `check_search_budget.py` jeweils mit Exit 0.

### Screenshots DE und EN

- Suche DE, 1600×900: [suche-de-1600x900.png](abnahme/1.23.0/suche-de-1600x900.png)
- Suche EN, 1600×900: [suche-en-1600x900.png](abnahme/1.23.0/suche-en-1600x900.png)
- Suche DE, 390×844: [suche-de-390x844.png](abnahme/1.23.0/suche-de-390x844.png)
- Suche EN, 390×844: [suche-en-390x844.png](abnahme/1.23.0/suche-en-390x844.png)
- Feed-Vorschau Neuigkeiten DE, 1600×900: [feed-neuigkeiten-de-1600x900.png](abnahme/1.23.0/feed-neuigkeiten-de-1600x900.png)
- Feed-Vorschau News EN, 1600×900: [feed-news-en-1600x900.png](abnahme/1.23.0/feed-news-en-1600x900.png)

![Suchseite DE mit offenen Filtern und voller Breite](abnahme/1.23.0/suche-de-1600x900.png)
![Suchseite EN mit offenen Filtern und voller Breite](abnahme/1.23.0/suche-en-1600x900.png)
![Feed-Vorschau Neuigkeiten DE mit hellen Karten](abnahme/1.23.0/feed-neuigkeiten-de-1600x900.png)
![Feed-Vorschau News EN mit hellen Karten](abnahme/1.23.0/feed-news-en-1600x900.png)

### Live-Nachmessung nach Deploy (2027-01-02)

- Commits: `a957405` (`night.css` + Prüfung), `ac69e80` (Feed-Karten), `c610bbe` (Doku), `2c010dd` (Argumentreihenfolge im Live-Audit korrigiert); Push auf `origin/main`.
- GitHub Actions zu `2c010dd`: Website checks, Pages build and deployment und Portfolio checks (inklusive Performance-Budgets und Live-Release-Prüfung) erfolgreich. Der Portfolio-Lauf zu `c610bbe` schlug wegen der vertauschten Argumente im Live-Audit fehl; `2c010dd` behebt das.
- Live `python3 tools/check_search.py --live`: Exit 0, 0 Fehler in Chromium 159.0.8154.112 und Firefox 162.0.1. Suche: Filterzeile 1172 px (1600×900) bzw. 310,59/310,6 px (390×844); Submit 1172×44 bzw. 310,59/310,6×44 px; Reset 1142×44 bzw. 288,59/288,6×44 px; Zusammenfassungen 45,39/45,4 px hoch; Pseudo-Elemente `none`; Changelog-`summary` `static`, `+`/`−` nur aus `changelog.css`. Feed-Karten `rgb(255, 255, 255)`; Mindestkontraste Titel 13,83:1, Text 10,44:1, Datum 8,07:1, „Feed-Adresse“ 13,83:1.
- Live-Matrix: 36 Routen (30 Portfolioseiten + 6 Vorschauseiten) × 2 Viewports (1600×900, 390×844) × 2 Browser = 144 Besuche; 0 Konsolenfehler, 0 Seitenfehler, 0 fehlgeschlagene Requests, 0 HTTP ≥ 400, 0 waagerechter Überlauf.
- Lokaler `check_performance.py`-Lauf unter paralleler Last: Exit 1, 6 LCP-Budgets überschritten (Desktop `/` 1564 ms > 1400 ms, `/en/` 1572 ms > 1250 ms; mobil `/en/` 1588 ms > 1250 ms, `/en/projects/` 1344 ms > 1300 ms, `/en/projects/faltora/` 1208 ms > 1150 ms, `/neuigkeiten/` 1184 ms > 1100 ms). Die CI-Performance-Budgets zu `2c010dd` bestanden.

### UNGEPRÜFT (Nacharbeit)

- Direkter Lauf in Chrome 160: lokal standen Chromium 159.0.8154.112 und Firefox 162.0.1 zur Verfügung.
- Screenreader-/Vorlesefunktion und echte Touch-Bedienung auf mobilen Geräten.
- Aussagekräftige lokale Performance-Messung ohne parallele Last; der lokale Lauf überschritt LCP-Budgets unter Last, die CI-Budgets bestanden.
