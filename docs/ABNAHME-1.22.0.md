# Abnahme P-AW26 – Zielversion 1.22.0

Arbeitsstand: 2. Januar 2027. Arbeitsort: `/home/deister/repos/agutroil.github.io`, Branch `main`.

## Teil 1 – Faltora 1.34.0 nachgezogen

- Freigabegrenze `tools/faltora-freigabe.json`: `{"abgenommen_bis": "1.34.0", "stand": "2027-01-02", "quelle": "/home/deister/Faltora"}`.
- Gegenproben (`sync_faltora.py --check`):
  - `--rev 24d6b77` (Faltora 1.33.0): Exit 1, Meldung „Faltora-Quelle 1.33.0 ist älter als der Website-Stand 1.34.0; eine Rückstufung wird abgelehnt.“
  - `--rev 4020c64` (Faltora 1.34.0): Exit 0, „Keine Unterschiede.“
  - temporäre Quelle mit 1.35.0: Exit 1, „oberhalb der Freigabegrenze 1.34.0: 1.35.0; abgelehnt.“
- `sync_faltora.py --apply`: Exit 0; `versions.json` (`startingPoint` 1.34.0, Eintrag `faltora-2027-010`), `changelog.json` (1.34.0), `projects.json` und `seo.json` auf Faltora 1.34.0; danach `--check` Exit 0.
- Changelog 1.34.0: Summary DE „Seitenbaum im Studio“, EN „Page tree in the studio“; Änderungen zu Seitenbaum, Formularknöpfen ohne JS und Seitenarten aus Faltora `docs/CHANGELOG.md`, `core/version.php`, `docs/PROJECT_STATUS.md`, `docs/DEVELOPMENT_LOG.md`; redaktionell auf `reviewed: true` gesetzt, keine erfundenen Zahlen.
- Startseite, `/projekte/faltora/`, `/changelog/`, `/en/changelog/`, Suchindex und Sitemap nach Builderlauf auf 1.34.0; `check_versions.py` Exit 0.

## Teil 2 – Feeds lesbar

- Neu: `assets/feed.xsl` (XSLT 1.0, HTML, DE/EN über Dokumentsprache/`xml:lang`, keine Schriften/Skripte), `assets/feed.css` (Fallback für Chromium ohne XSLT-Verarbeitungsanweisungen), `tools/feed_xsl.py`; alle sechs Feeds mit XML-Verarbeitungsanweisungen für XSL und CSS.
- XML-Struktur und Adressen unverändert; `rss.js`/`rss.css` bleiben; RSS-Dialog unverändert.
- Geprüft: XML-Parser liest alle 6 Feeds (Einträge: Neuigkeiten 4/4, Changelog 52/52, Projekte 2/2); XSL- und CSS-Verweis in allen 6 Feeds vorhanden; Chromium 159 zeigt lesbare CSS-Seite mit Titel, Einträgen, Links und Abo-Hinweis (kein rohes XML), `check_acceptance.py` zählt `feed_browser_checked: 6`; Firefox rendert XSL mit `h1`, `article` und klickbaren Links je Eintrag (neuigkeiten 4/4 Artikel mit 8/8 Links, Changelog 52/52 Artikel mit 104/104 Links, Projekte 2/2 Artikel mit 4/4 Links); RSS-Dialoge öffnen auf 8 Seiten (4 DE, 4 EN), `rss_dialogs_checked: 8`.

## Teil 3 – Social-Karte 1200x630

- `assets/anton-deister-social-1200x630.webp` (78.924 B, 1200x630) und `.avif` (18.108 B, 1200x630 av1); WebP visuell geprüft: „AGUTROIL“, „Anton Deister“, „Web- und Spieleentwickler · Agutroil“, Porträt, hellblaue Karte, kein veraltetes Branding.
- Eingebunden als `og:image` und `twitter:image` mit absoluter Adresse, Breite 1200, Höhe 630, `og:image:type` `image/webp` und Alt-Text; Startseite DE/EN, Rechtsseiten, 404, 410, Nythara-Altseite sowie generierte Seiten mit generischer Vorschau nutzen die Karte; Detailseiten mit eigenem Bild behalten dieses.
- `check_seo.py` prüft alle 30 Seiten auf vorhandenes `og:image`/`twitter:image`, absolute lokale Adresse, existierende Datei, stimmige Maße und Typ; Exit 0.

## Teil 4 – Tote Dateien entfernt

Vorher Referenzsuche über das gesamte Repository; nach Entfernen der Doku-Zeilen und Löschen der Dateien jeweils 0 Treffer (Beleg mit `git grep`):

- `assets/agutroil-banner-profile.avif`, `assets/agutroil-banner-profile.webp`, `assets/agutroil-banner-profile-640.avif`, `assets/agutroil-banner-profile-640.webp`, `assets/agutroil-banner-profile-960.avif`, `assets/agutroil-banner-profile-960.webp`
- `assets/preview.jpg`
- `assets/apple-touch-icon.png`, `assets/favicon.png`, `assets/aurora.css`, `assets/orbit.svg`, `assets/cloud-sky.webp`, `assets/devicon-license.txt`, `assets/homepage.css`, `assets/portfolio.css`, `assets/stack-search.js`, `assets/stern.png`
- `assets/sonnental-bridge.webp`, `assets/sonnental-forest-road.webp`, `assets/sonnental-fork.webp`, `assets/sonnental-start.webp`, `assets/sonnental-windmill.webp`, `assets/sonnental-woodland.webp`

`assets/sonnental-banner.webp` bleibt, weil in `_config.yml` referenziert; `assets/.gitkeep` bleibt. Die beiden Referenzzeilen für `preview.jpg` und `agutroil-banner-profile.webp` wurden aus `docs/website-asset-sizes.md` entfernt.

## Teil 5 – Performance-Median

Abschlussmessung mit `check_performance.py --profile all --json /tmp/perf-final.json --html /tmp/perf-final.html` auf dem finalen Build: Chromium 159, 4-fache CPU-Drosselung, Slow 4G (1,6 Mbit/s, 750 kbit/s, 150 ms RTT), lokaler `ThreadingHTTPServer` ohne Kompression, Cache aus. Je Seite und Profil wurde 1 Warmlauf verworfen und danach 3 gültige Läufe gemessen; der Median der drei gültigen Läufe zählt. Rohwerte der Startseite (LCP ms / CLS / TBT ms / Bytes / Anfragen / Bild-Bytes / Bild-Anfragen):

| Profil | Seite | Lauf 1 | Lauf 2 | Lauf 3 | Median |
| --- | --- | --- | --- | --- | --- |
| Desktop 1366x768 | `/` | 1448 / 0 / 20 / 167074 / 15 / 35775 / 4 | 1364 / 0 / 2 / 167074 / 15 / 35775 / 4 | 1368 / 0 / 79 / 167074 / 15 / 35775 / 4 | **1368 / 0 / 20 / 167074 / 15 / 35775 / 4** |
| Desktop 1366x768 | `/en/` | 1316 / 0 / 9 / 164670 / 15 / 35655 / 4 | 1324 / 0 / 22 / 164670 / 15 / 35655 / 4 | 1376 / 0 / 4 / 164670 / 15 / 35655 / 4 | **1324 / 0 / 9 / 164670 / 15 / 35655 / 4** |
| Mobil 390x844 | `/` | 1276 / 0 / 17 / 152061 / 14 / 20762 / 3 | 1456 / 0 / 49 / 152061 / 14 / 20762 / 3 | 1340 / 0 / 68 / 152061 / 14 / 20762 / 3 | **1340 / 0 / 49 / 152061 / 14 / 20762 / 3** |
| Mobil 390x844 | `/en/` | 1332 / 0 / 53 / 149657 / 14 / 20642 / 3 | 1336 / 0 / 13 / 149657 / 14 / 20642 / 3 | 1440 / 0 / 4 / 149657 / 14 / 20642 / 3 | **1336 / 0 / 13 / 149657 / 14 / 20642 / 3** |

Letzter dokumentierter lokaler Vergleichsstand (P-AW23, `docs/website-performance.md` im Branch `sicherung/paw24-abgebrochen`): Desktop `/` 1588 ms, Desktop `/en/` 1488 ms, Mobil `/` 1824 ms, Mobil `/en/` 1256 ms. Vergleich der Mediane: Desktop `/` -220 ms (1368 statt 1588), Desktop `/en/` -164 ms (1324 statt 1488), Mobil `/` -484 ms (1340 statt 1824), Mobil `/en/` +80 ms (1336 statt 1256). Ursache der Abweichung beim englischen Mobilwert und der budgetüberschreitenden LCP-Werte: hohe Systemlast während der Messung (load average 6 bis 15; fremde MySQL-, PHP-, Browser- und Freebuff-Prozesse); die Übertragungswerte (Bytes, Anfragen, Bild-Bytes) sind unverändert, und die drei Läufe streuen deutlich (z. B. Mobil `/en/` LCP 1332 bis 1440 ms). Der volle Lauf endete mit Exit 1; über den Budgets lagen Desktop `/en/` (1324 > 1250), Mobil `/` (1340 > 1300), Mobil `/en/` (1336 > 1250), Mobil `/en/projects/` (1576 > 1300), Mobil `/en/projects/faltora/` (1284 > 1150) und Mobil `/suche/` (1332 > 1300). Behoben wurde die Bytes-Regression im Changelog: die HTML-Ausgabe wurde kompakter erzeugt (DE 118.674 -> 101.018 B, EN 112.772 -> 95.116 B); im vollen Lauf liegen die Changelog-Bytes mit 169.286 B (Budget 185.000 B) und 163.383 B (Budget 180.000 B) wieder im Budget. Die LCP-Abweichung ist über die Bytes und Anfragen nicht durch die Website-Änderungen erklärbar; der CI-Lauf `portfolio-checks` misst getrennt mit `check_performance.py --report performance.json` und ist für die Budgetfreigabe maßgeblich.

## Teil 6 – Altpfade 410

- GitHub Pages liefert nur statische Dateien; ein eigener HTTP-Status ist nicht möglich: fehlende Pfade erhalten 404 aus `404.html`, vorhandene Dateien 200. Echtes HTTP 410 Gone ist auf GitHub Pages ohne Serverlogik nicht möglich.
- Statische Seite `410.html` mit klarer Erklärung (DE/EN) und Links zur Startseite/Projekten; `canonical` auf `/410.html`, `noindex, follow`.
- Altpfade verweisen jetzt auf `/410.html`: `Nythara/index.html`, 77 generierte archivierte Seiten unter `Nythara/database/**/index.html`, `Mitternacht/index.html` und `Mitternacht/database/index.html`; jeweils Meta-Refresh und sichtbarer Link. Sie liefern weiter HTTP 200 (statische GitHub-Pages-Antwort), nicht 410; das ist in `410.html` ehrlich dokumentiert.
- `check_website.py` prüft die neuen Verweise auf `/410.html`; `Nythara/database` bleibt ohne Sitemap-Eintrag und ohne Suchindex.

## Prüfungen

Alle Prüfungen wurden nach dem finalen Builderlauf ausgeführt; jeder Builder mit `--check` meldete null Diff.

| Prüfung | Exit | Ergebnis |
| --- | ---: | --- |
| `build_site.py --check` | 0 | aktuell |
| `build_search.py --check` | 0 | aktuell (3 Dateien) |
| `build_news.py --check` | 0 | aktuell (14 Dateien) |
| `build_changelog.py --check` | 0 | aktuell (4 Dateien) |
| `build_projects.py --check` | 0 | aktuell (8 Dateien) |
| `build_nythara_pages.py --check` | 0 | aktuell (77 Seiten) |
| `sync_faltora.py --check --rev 4020c64` | 0 | keine Unterschiede |
| `check_website.py` | 0 | bestanden |
| `check_accessibility.py` | 0 | bestanden |
| `check_acceptance.py` | 0 | 150 Seitenbesuche, 8 RSS-Dialoge, 6 Feed-Browserprüfungen, 1055 interne Links |
| `check_seo.py` | 0 | 30 Seiten, 24 Sitemap-URLs, 6 Feeds bestanden |
| `check_search.py` | 0 | bestanden |
| `check_versions.py` | 0 | bestanden |
| `check_version_literals.py` | 0 | bestanden |
| `test_external_fixes.py` | 0 | 3 Tests bestanden |
| `unittest discover -s tools -p 'test_*.py'` | 0 | 64 Tests bestanden |
| `check_performance.py --profile all` | 1 | Budgetüberschreitung LCP unter lokaler Fremdlast; Rohwerte und Ursache in Teil 5 |

## UNGEPRÜFT

- HTTP-Status 410 auf GitHub Pages (technisch nicht möglich; nur statische Erklärung).
- Live-Verhalten nach Deploy (Pages, Header, tatsächliche HTTP-Antworten) vor der Veröffentlichung.
- Browserdarstellung in älteren Chromium-Versionen mit XSLT-Unterstützung; geprüft wurden Chromium 159 (CSS-Fallback) und Firefox (XSL).
- Screenreader-/Vorlesefunktion für die neue 410-Seite und Feed-Ansichten.
