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
- Die Performance wurde nicht neu gemessen; es gelten die P-AW26-Werte.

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
- Live-Verhalten nach Deploy (Pages-Deployment, HTTP-Antworten, Header und Browserdarstellung auf `https://agutroil.github.io`) vor der Veröffentlichung; wird nach dem Push geprüft.
- Screenreader-/Vorlesefunktion und echte Touch-Bedienung auf mobilen Geräten für die Vorschauseiten.
- Performance-Messung: laut Auftrag nicht neu gemessen; die P-AW26-Werte bleiben maßgeblich.
- Externer GitHub-Link wurde beim Test mit HTTP 200 erreicht; die Verfügbarkeit dieses externen Ziels kann sich außerhalb der Website ändern.
