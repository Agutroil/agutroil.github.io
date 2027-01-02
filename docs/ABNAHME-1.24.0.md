# Abnahme P-AW29 – Zielversion 1.24.0

## Befund

- Faltora 1.35.0 (Editor: 33 Bausteine vereinheitlicht, Stand 2027-01-02) war abgenommen, fehlte aber auf der Website. Die Website zeigte zuvor Faltora 1.34.0 (Seitenbaum im Studio).
- Für 1.35.0 gibt es keine eigenständige, belegte Portfolio-Neuigkeit. Deshalb wurde keine Neuigkeit erfunden; `tools/content/news.json` bleibt unverändert bei vier Einträgen.
- Zahlenkontrolle: Die sechs Kennzahlen 60 Vorlagen, 20 Branchen, 20 Farbstile, 15 Designfamilien, 16 Module und 2 Sprachen sind auf Startseite, Faltora-Projektseite und in den strukturierten Daten gleich. Die Startseite zeigt sie in der Kennzahlenleiste und im Faltora-Detail, die Projektseite in den Fähigkeiten und in der Beschreibung. Zusätzlich vorkommende Nennungen in Neuigkeiten, Suche, Changelog und Suchergebnis-Zählern stimmen mit denselben Werten überein. Die Abschnitte Technologien und FAQ enthalten keine dieser sechs Kennzahlen und damit auch keine abweichenden Zahlen.
- **Abweichende Stellen: keine.** Die Prüfung über alle erzeugten HTML-Seiten, beide Sprachen und die strukturierten Daten ergab 0 Abweichungen. Es mussten daher keine Zahlen im Inhalt korrigiert werden; die Prüfung wurde als dauerhafte Kontrolle in `tools/check_versions.py` und den Tests ergänzt.
- Performance-Befund: Der lokale Lauf von `tools/check_performance.py` ohne parallele Browser- oder CI-Last endete mit Exit-Code 1. Vier Desktop-LCP-Budgets wurden überschritten: `/` 1428 ms statt 1400 ms, `/en/` 1516 ms statt 1250 ms, `/projekte/` 1492 ms statt 1200 ms und `/en/projects/` 1336 ms statt 1200 ms. Das wird nicht schöngerechnet; die vollständigen Messwerte stehen unten. Alle Mobil-Budgets, alle CLS-Budgets und alle Byte-Budgets wurden eingehalten.

## Umsetzung

- **Synchronisierung:** `tools/faltora-freigabe.json` steht auf `abgenommen_bis: 1.35.0`. `sync_faltora.py` hat die Faltora-Inhalte übernommen; der abschließende Test gegen Faltora HEAD `0e72e28` meldet „Keine Unterschiede.“
- **Changelog:** 53 Einträge, alle Versionen eindeutig, 1.35.0 steht oben, 1.34.0 direkt darunter. Der 1.35.0-Eintrag hat das Datum 2027-01-02 und beschreibt in DE und EN sachlich: einheitliche Aktionen der 33 Bausteine, Ein-Schritt-Rücknahme, Entfernen-Bestätigung, Konfliktbehandlung, sichtbare Duplikatmarkierung, Fokus-Rückgabe, 44-px-Ziele sowie Deutsch und Englisch. Je Sprache sechs Punkte; DE und EN haben dieselben Einträge, Daten und Anzahlen. Der 0.7.0-Sonderfall bleibt wie bisher nicht erzeugt.
- **Versionen und Seiten:** `versions.json` hat `startingPoint` 1.35.0 mit dem geprüften Eintrag `faltora-2027-011`. Die Faltora-Projektseite zeigt Version 1.35.0, Status „in Bearbeitung“ und Datum 2027-01-02; beide Changelog-Links zeigen auf `#v1-35-0`. Die Startseite zeigt „Faltora Studio 1.35.0“; die strukturierten Daten tragen `softwareVersion` 1.35.0. Sitemap (24 URLs), Suchindex (170 Einträge) und beide Changelog-Feeds (je 53 Einträge) sind nach dem Builderlauf aktuell. Es wurden keine neuen Seiten angelegt.
- **Zahlenprüfung:** `check_versions.py` prüft jetzt die sichtbaren Zahlen in allen HTML-Seiten beider Sprachen, die Kennzahlenleiste, die Fähigkeiten der Faltora-Projektseite, `featureList` und `additionalProperty` sowie Dubletten, Reihenfolge und DE/EN-Gleichstand des Changelogs. Zwei neue Tests decken die Zahlenprüfung und die Sprachbalance ab. `statistics.json` bleibt die zentrale Quelle (60/20/20/15/16/2).
- **Portfolio-Version:** per `bump_portfolio_version.py` von 1.23.0 auf 1.24.0 gesetzt (`P-AW29`, 2027-01-02, Nutzen DE/EN „Die Website zeigt Faltora 1.35.0 und einheitliche Zahlen auf allen Seiten.“ / „The website shows Faltora 1.35.0 and consistent figures across all pages.“). Tests und `search-scope.json` (Dokument mit `include: false`) sind angepasst.

## Messwerte Performance (lokal, ohne parallele Last)

Lauf: `python3 tools/check_performance.py --json /tmp/paw29_perf.json --html /tmp/paw29_perf.html`, Chromium 159.0.8154.112, 4x CPU-Drosselung, Slow 4G, drei Messläufe je Seite nach einem verworfenen Aufwärmlauf, Median. **Exit-Code 1.** Der Lauf startete ohne parallele Browser-, CI- oder Sonst-Last; der vorherige abgebrochene Versuch lieferte keine Messwerte und ist hier nicht enthalten.

| Seite | LCP Desktop (ms) | Budget Desktop | CLS Desktop | TBT Desktop | Bytes Desktop | LCP Mobil (ms) | Budget Mobil | CLS Mobil | TBT Mobil | Bytes Mobil | Befund |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| `/` | 1428 | 1400 | 0.0000 | 34 | 167054 | 1216 | 1300 | 0.0000 | 37 | 152041 | Desktop LCP |
| `/en/` | 1516 | 1250 | 0.0000 | 26 | 164650 | 1240 | 1250 | 0.0000 | 22 | 149637 | Desktop LCP |
| `/changelog/` | 1000 | 1100 | 0.0000 | 42 | 158421 | 952 | 1200 | 0.0000 | 28 | 151974 | ok |
| `/en/changelog/` | 1012 | 1100 | 0.0000 | 46 | 152018 | 876 | 1200 | 0.0000 | 30 | 145571 | ok |
| `/projekte/` | 1492 | 1200 | 0.0016 | 68 | 90254 | 928 | 1150 | 0.0000 | 48 | 83807 | Desktop LCP |
| `/en/projects/` | 1336 | 1200 | 0.0011 | 44 | 89821 | 1112 | 1300 | 0.0000 | 59 | 83374 | Desktop LCP |
| `/projekte/faltora/` | 1128 | 1300 | 0.0000 | 0 | 122043 | 948 | 1150 | 0.0000 | 0 | 96677 | ok |
| `/en/projects/faltora/` | 1156 | 1300 | 0.0000 | 0 | 123582 | 952 | 1150 | 0.0000 | 0 | 96160 | ok |
| `/neuigkeiten/` | 1024 | 1100 | 0.0000 | 0 | 78483 | 880 | 1100 | 0.0000 | 0 | 72036 | ok |
| `/en/news/` | 944 | 1100 | 0.0000 | 0 | 77953 | 872 | 1100 | 0.0000 | 0 | 71506 | ok |
| `/suche/` | 1080 | 1250 | 0.0000 | 74 | 432492 | 1028 | 1300 | 0.0000 | 84 | 426045 | ok |
| `/en/search/` | 1096 | 1250 | 0.0000 | 81 | 432259 | 1040 | 1250 | 0.0000 | 89 | 425812 | ok |
| `/impressum.html` | 664 | 800 | 0.0000 | 0 | 33448 | 652 | 1000 | 0.0000 | 0 | 27001 | ok |
| `/legal-notice.html` | 640 | 800 | 0.0000 | 0 | 33313 | 640 | 1000 | 0.0000 | 0 | 26866 | ok |
| `/404.html` | 900 | 950 | 0.0000 | 46 | 60017 | 848 | 1000 | 0.0000 | 0 | 53570 | ok |

Gesamt: maximaler CLS 0.0016 (Desktop `/projekte/`), Mobil 0.0000. Alle Bytes- und CLS-Budgets eingehalten. Vier Desktop-LCP-Budgets überschritten; das ist ein offener Befund und keine bestandene Performance-Prüfung.

## Prüfmatrix

Alle Prüfungen liefen nach dem finalen Builderlauf. Die Browserprüfungen nutzten echte Chromium- und Firefox-Seiten gegen einen lokalen HTTP-Server.

| Prüfung | Exit | Ergebnis / Rohwerte |
| --- | ---: | --- |
| `build_site.py --check` | 0 | 77 Nythara-Seiten erzeugt; Portfolio, Shared Layout und News aktuell |
| `build_search.py --check` | 0 | 3 Suchdateien aktuell |
| `sync_faltora.py --check` | 0 | Quelle `/home/deister/Faltora` (`0e72e28`), Freigabegrenze 1.35.0, 42 Quellversionen, 53 geplante Einträge; „Keine Unterschiede.“; Hinweis 0.7.0 nicht erzeugt |
| `check_versions.py` | 0 | PASS: Versionen, 60/20/20/15/16/2, strukturierte Daten, Changelog-Dubletten/Reihenfolge/DE-EN-Parität und News stimmen |
| `check_version_literals.py` | 0 | PASS: keine fest verdrahteten Portfolio-Versionsliterale außerhalb der Ausnahmen |
| `check_website.py` | 0 | 320 Produktionsdateien, 8989283 Bytes, 119 HTML-Seiten, 2651 interne Referenzen, 24 Sitemap-URLs, 0 Privacy-Funde |
| `check_accessibility.py` | 0 | bestanden, 0 Befunde (statische Barrierefreiheitsprüfung) |
| `check_seo.py` | 0 | 30 Seiten, 30 eindeutige Titel/Beschreibungen, 24 indexierbare Seiten, 24 Sitemap-URLs, 14 Sprachpaare, 6 gültige Feeds |
| `check_search.py` | 0 | 170 Einträge, 186831 Bytes, 22 Suchanfragen; Chromium 159.0.8154.112 und Firefox 162.0.1 bestanden, 0 Fehler; längste Suchzeit 55,7 ms (Grenze 250 ms) |
| `check_search_budget.py` | 0 | Ist 186831 Bytes, Grenze 260000 Bytes, Rest 73169 Bytes, 170 Einträge |
| `check_acceptance.py` | 0 | 150 Seitenbesuche (30 Seiten × 5 Breiten, Chromium), 1059 interne Links, 6 gültige Feeds, 120 Feed-Einträge je Browser, 366 Tastaturlinks je Browser, Feed-Vorschauen in Chromium und Firefox; bestanden |
| Unittests (`unittest discover -s tools -p 'test_*.py'`) | 0 | 66 Tests bestanden |
| `check_performance.py` | 1 | Befund: vier Desktop-LCP-Budgets überschritten (siehe Tabelle oben) |

### Browsermatrix 1600×900 und 390×844

Zusätzlich zur Abnahme wurden alle 30 Portfolioseiten und alle 6 Feed-Vorschauseiten (36 Routen) in Chromium und Firefox bei genau 1600×900 und 390×844 geprüft: 72 Besuche je Browser, insgesamt 144. Erfasst wurden Konsolenfehler, Seitenfehler, fehlgeschlagene Requests, HTTP-Antworten ≥ 400 und waagerechter Überlauf (`scrollWidth > innerWidth`).

| Browser | Routen | Viewports | Besuche | Konsolenfehler | Seitenfehler | Fehlgeschlagene Requests | HTTP ≥ 400 | Waagerechter Überlauf |
| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Chromium 159.0.8154.112 | 36 | 1600×900, 390×844 | 72 | 0 | 0 | 0 | 0 | 0 |
| Firefox 162.0.1 | 36 | 1600×900, 390×844 | 72 | 0 | 0 | 0 | 0 | 0 |

Die 36 Routen sind die 30 Routen aus `tools/check_acceptance.py` (`PAGE_PATHS`) plus `/projekte/feed/`, `/en/projects/feed/`, `/neuigkeiten/feed/`, `/en/news/feed/`, `/changelog/feed/` und `/en/changelog/feed/`.

## Screenshots der Abnahme

Alle sechs bestehenden Screenshots unter `docs/abnahme/1.23.0/` wurden im Rahmen von P-AW29 selbst angesehen:

- [suche-de-1600x900.png](abnahme/1.23.0/suche-de-1600x900.png): Suchseite DE bei 1600×900; helle Karten, Filterzeile über volle Breite, Schalter mit mindestens 44 px Höhe, kein `+`-Pseudo-Element.
- [suche-en-1600x900.png](abnahme/1.23.0/suche-en-1600x900.png): Suchseite EN bei 1600×900; gleiche helle Darstellung und volle Breite.
- [suche-de-390x844.png](abnahme/1.23.0/suche-de-390x844.png): Suchseite DE mobil bei 390×844; kein waagerechter Überlauf, Filter und Schalter vollflächig, mindestens 44 px hoch.
- [suche-en-390x844.png](abnahme/1.23.0/suche-en-390x844.png): Suchseite EN mobil bei 390×844; gleiche Darstellung.
- [feed-neuigkeiten-de-1600x900.png](abnahme/1.23.0/feed-neuigkeiten-de-1600x900.png): Feed-Vorschau Neuigkeiten DE bei 1600×900; weiße Karten, dunkle Schrift, sichtbarer Kasten Feed-Adresse.
- [feed-news-en-1600x900.png](abnahme/1.23.0/feed-news-en-1600x900.png): Feed-Vorschau News EN bei 1600×900; weiße Karten, dunkle Schrift, sichtbarer Kasten Feed-Adresse.

Die Dateien sind die bestehenden Abnahme-Screenshots der P-AW27-Nacharbeit (1.23.0); sie wurden in P-AW29 gesichtet, nicht neu aufgenommen.

## Suchbudget und Dokumentation

- Suchindex: 186831 Bytes, Grenze 260000 Bytes, Rest 73169 Bytes, 170 Einträge.
- `docs/ABNAHME-1.24.0.md` ist in `tools/content/search-scope.json` mit `include: false` geführt und damit nicht Teil des öffentlichen Suchindex.
- `check_search.py` bestätigt die hellen Oberflächen für Suche, Changelog und alle sechs Feed-Vorschauen in beiden Browsern bei 1600×900 und 390×844 (0 Fehler).

## UNGEPRÜFT

- GitHub Actions, GitHub Pages und Live-Nachmessung auf `https://agutroil.github.io`: zum Zeitpunkt dieses Commits noch nicht durchgeführt. Die Prüfung folgt nach dem Push und wird im Abschlussbericht ausgewiesen.
- CI-Performance-Budgets: nicht Inhalt dieses lokalen Laufs; der lokale Lauf überschritt vier Desktop-LCP-Budgets (siehe oben).
- Direkter Lauf in Chrome 160: lokal standen Chromium 159.0.8154.112 und Firefox 162.0.1 zur Verfügung.
- Screenreader-/Vorlesefunktion und echte Touch-Bedienung auf mobilen Geräten.
- Aussagekräftige lokale Performance-Messung ohne parallele Last ist erfolgt, überschreitet aber die Desktop-LCP-Budgets; siehe Befund und Tabelle.
