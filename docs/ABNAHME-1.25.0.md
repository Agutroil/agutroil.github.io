# Abnahme P-AW30 – Zielversion 1.25.0

## Befund und Ursache

Die vier Desktop-LCP-Seiten (`/`, `/en/`, `/projekte/`, `/en/projects/`) luden im vorhandenen Profil (Chromium 159.0.8154.112, 4× CPU-Drosselung, Slow 4G, leerer Cache, lokaler `ThreadingHTTPServer` ohne Kompression) vor dem LCP zuerst mehrere externe Stylesheets. Auf `/` und `/en/` waren es 6 render-blockierende CSS-Dateien mit 53019 Bytes (`night`, `projects`, `breeze`, `footer-links`, `news`, `home-overview`), auf `/projekte/` und `/en/projects/` 5 Dateien mit 32008 Bytes (`base`, `breeze`, `footer-links`, `news`, `projects-catalog`). Blockierendes JavaScript gab es nicht (0 Dateien, 0 Bytes); die vorhandenen Skripte sind `defer`.

Schriften sind keine Ursache: Auf allen vier Seiten gab es 0 Font-Anfragen und 0 `@font-face`-Regeln, die Gestaltung nutzt Systemschriften (`system-ui`, `ui-monospace`). Ein Font-Preload ist daher weder vorhanden noch nötig.

Das LCP-Element war auf allen vier Seiten ein Bild im `<picture>`-Element:
- `/` und `/en/`: Porträt `/assets/anton-deister-profile-320.avif` (5112 Bytes), `sizes="(max-width: 640px) 180px, 220px"`, `width="560"`/`height="700"` (natürlich 220×275), `loading="eager"`, `fetchpriority="high"` war bereits gesetzt. Die LCP-Kette: TTFB 158.5 bzw. 153.8 ms, Navigation `responseEnd` 697.8 bzw. 631.1 ms, LCP `loadTime` 1277.6 bzw. 1211.7 ms, `renderTime` 1516 bzw. 1396 ms. Das Porträt begann erst nach den blockierenden CSS-Dateien (263.4 bzw. 279.1 ms).
- `/projekte/` und `/en/projects/`: erste Projektkarte `/assets/faltora-studio/1.28.1/de|en/01-dashboard-640.avif` (11196 bzw. 11076 Bytes), `sizes="(max-width: 640px) calc(100vw - 84px), (max-width: 900px) 44vw, 420px"`, `width="1920"`/`height="1080"`, `loading="lazy"`, kein `fetchpriority`. Die LCP-Kette: TTFB 158.0 bzw. 157.3 ms, Navigation `responseEnd` 239.4 bzw. 236.2 ms, `loadTime` 1074.4 bzw. 1025.5 ms, `renderTime` 1096 bzw. 1060 ms. Das Bild startete erst bei 809.7 bzw. 764.2 ms, nach `breeze.avif`, weil der Lazy-Load erst nach dem CSS-Layout wirksam wurde.

Vorher-Median aus drei kalten Läufen je Seite (P-AW30-Basismessung, `/tmp/paw30_before_perf.json`): `/` 1320 ms (1288/1320/1320), `/en/` 1284 ms (1284/1288/1184), `/projekte/` 988 ms (984/1000/988), `/en/projects/` 1032 ms (1016/1068/1032). Systemlast 1 min: 2.28–3.11 auf 4 Kernen. Die einzelnen kalten Diagnoseläufe lagen wegen der Lastschwankung bei 1516/1396/1096/1060 ms. Die zuvor aus P-AW29 gemeldeten Überschreitungen (1428/1516/1492/1336 ms) waren damit auf die blockierenden CSS-Dateien und die Lazy-Ladung des ersten Projektbildes zurückzuführen, nicht auf Inhalte, Bilderqualität oder Schriften.

### Rohwerte der Diagnose (ein kalter Lauf je Seite)

### Vorher-Diagnose (ein kalter Lauf je Seite, Chromium 159.0.8154.112, 4× CPU, Slow 4G, Loadavg 1 min 2.28–3.11 (24 Proben))

| Seite | LCP (ms) | Element / currentSrc | sizes / width×height / loading / fetchpriority | TTFB / nav responseEnd (ms) | LCP loadTime / renderTime (ms) | block. CSS | block. JS | Schriften | Preloads | Anfragen bis LCP |
| --- | ---: | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| `/` | 1516 | `picture > img` / `/assets/anton-deister-profile-320.avif` | (max-width: 640px) 180px, 220px / 560×700 / eager / high | 158.5 / 697.8 | 1277.6 / 1516.0 | 6 (53019 B) | 0 (0 B) | 0 (0 B; keine @font-face) | 0 | 14 |
| `/en/` | 1396 | `picture > img` / `/assets/anton-deister-profile-320.avif` | (max-width: 640px) 180px, 220px / 560×700 / eager / high | 153.8 / 631.1 | 1211.7 / 1396.0 | 6 (53019 B) | 0 (0 B) | 0 (0 B; keine @font-face) | 0 | 14 |
| `/projekte/` | 1096 | `picture > img` / `/assets/faltora-studio/1.28.1/de/01-dashboard-640.avif` | (max-width: 640px) calc(100vw - 84px), (max-width: 900px) 44vw, 420px / 1920×1080 / lazy / — | 158.0 / 239.4 | 1074.4 / 1096.0 | 5 (32008 B) | 0 (0 B) | 0 (0 B; keine @font-face) | 0 | 11 |
| `/en/projects/` | 1060 | `picture > img` / `/assets/faltora-studio/1.28.1/en/01-dashboard-640.avif` | (max-width: 640px) calc(100vw - 84px), (max-width: 900px) 44vw, 420px / 1920×1080 / lazy / — | 157.3 / 236.2 | 1025.5 / 1060.0 | 5 (32008 B) | 0 (0 B) | 0 (0 B; keine @font-face) | 0 | 11 |

**Vorher: Anfragen bis LCP (Start → Ende ms, Typ, Pfad, Bytes)**

- `/`:
  - 237.3 → 720.9 ms, link, `/assets/night.min.css?v=898b262b3e26`, 15898 B
  - 242.0 → 623.5 ms, link, `/assets/projects.min.css?v=0a31fcb742ce`, 8220 B
  - 243.5 → 705.3 ms, link, `/assets/breeze.min.css?v=fbdcd6f02066`, 13000 B
  - 245.0 → 818.3 ms, script, `/assets/studio-gallery.js?v=c383e143cbf5`, 6638 B
  - 246.0 → 893.8 ms, script, `/assets/portfolio.js?v=1f51475201`, 5507 B
  - 247.7 → 885.5 ms, script, `/assets/night.js?v=c3212f1191`, 2150 B
  - 248.6 → 572.1 ms, link, `/assets/footer-links.min.css?v=9d987a062b`, 4929 B
  - 250.1 → 582.0 ms, link, `/assets/news.min.css?v=f7f8a3b4a1`, 5494 B
  - 250.3 → 765.4 ms, link, `/assets/home-overview.css?v=4d37b1fc1bc2`, 5478 B
  - 263.4 → 780.6 ms, img, `/assets/anton-deister-profile-320.avif`, 5112 B
  - 780.9 → 990.7 ms, css, `/assets/breeze.avif`, 10335 B
  - 1272.6 → 1530.5 ms, img, `/assets/faltora-studio/1.28.1/de/01-dashboard-640.avif`, 11196 B
  - 1272.8 → 1516.3 ms, img, `/assets/agutroil-clouds-640.avif`, 8378 B
  - 1512.4 → 1673.5 ms, other, `/assets/gold-star-32.png`, 1282 B
- `/en/`:
  - 246.1 → 705.6 ms, link, `/assets/night.min.css?v=6f7bacfb3d`, 15898 B
  - 249.5 → 638.8 ms, link, `/assets/projects.min.css?v=0a31fcb742ce`, 8220 B
  - 251.0 → 691.0 ms, link, `/assets/breeze.min.css?v=fbdcd6f02066`, 13000 B
  - 252.5 → 856.4 ms, script, `/assets/studio-gallery.js?v=c383e143cbf5`, 6638 B
  - 253.4 → 848.7 ms, script, `/assets/portfolio.js?v=1f51475201`, 5507 B
  - 254.7 → 871.7 ms, script, `/assets/night.js?v=c3212f1191`, 2150 B
  - 255.5 → 578.8 ms, link, `/assets/footer-links.min.css?v=9d987a062b`, 4929 B
  - 258.2 → 586.2 ms, link, `/assets/news.min.css?v=f7f8a3b4a1`, 5494 B
  - 258.7 → 780.9 ms, link, `/assets/home-overview.css?v=4d37b1fc1bc2`, 5478 B
  - 279.1 → 788.8 ms, img, `/assets/anton-deister-profile-320.avif`, 5112 B
  - 794.8 → 1006.4 ms, css, `/assets/breeze.avif`, 10335 B
  - 1202.6 → 1455.6 ms, img, `/assets/faltora-studio/1.28.1/en/01-dashboard-640.avif`, 11076 B
  - 1202.9 → 1440.8 ms, img, `/assets/agutroil-clouds-640.avif`, 8378 B
  - 1354.3 → 1508.6 ms, other, `/assets/gold-star-32.png`, 1282 B
- `/projekte/`:
  - 217.1 → 509.4 ms, link, `/assets/base.min.css?v=394a6909d3`, 4626 B
  - 219.1 → 584.4 ms, link, `/assets/breeze.min.css?v=fbdcd6f02066`, 13000 B
  - 219.6 → 530.7 ms, link, `/assets/footer-links.min.css?v=9d987a062b`, 4929 B
  - 220.1 → 538.5 ms, link, `/assets/news.min.css?v=f7f8a3b4a1`, 5494 B
  - 221.4 → 500.9 ms, link, `/assets/projects-catalog.min.css?v=01c011f5513b`, 3959 B
  - 222.2 → 553.4 ms, script, `/assets/portfolio.js?v=1f51475201`, 5507 B
  - 223.2 → 673.2 ms, script, `/assets/projects-catalog.js?v=6f2b0315024b`, 3362 B
  - 596.7 → 807.9 ms, css, `/assets/breeze.avif`, 10335 B
  - 809.7 → 1071.1 ms, img, `/assets/faltora-studio/1.28.1/de/01-dashboard-640.avif`, 11196 B
  - 810.9 → 1049.0 ms, img, `/assets/agutroil-clouds-640.avif`, 8378 B
  - 935.8 → 1095.6 ms, other, `/assets/gold-star-32.png`, 1282 B
- `/en/projects/`:
  - 221.7 → 490.2 ms, link, `/assets/base.min.css?v=394a6909d3`, 4626 B
  - 223.6 → 581.0 ms, link, `/assets/breeze.min.css?v=fbdcd6f02066`, 13000 B
  - 223.8 → 514.6 ms, link, `/assets/footer-links.min.css?v=9d987a062b`, 4929 B
  - 225.7 → 536.7 ms, link, `/assets/news.min.css?v=f7f8a3b4a1`, 5494 B
  - 226.9 → 505.5 ms, link, `/assets/projects-catalog.min.css?v=01c011f5513b`, 3959 B
  - 230.6 → 543.3 ms, script, `/assets/portfolio.js?v=1f51475201`, 5507 B
  - 231.5 → 663.9 ms, script, `/assets/projects-catalog.js?v=6f2b0315024b`, 3362 B
  - 588.7 → 798.6 ms, css, `/assets/breeze.avif`, 10335 B
  - 764.2 → 1023.2 ms, img, `/assets/faltora-studio/1.28.1/en/01-dashboard-640.avif`, 11076 B
  - 764.3 → 1008.6 ms, img, `/assets/agutroil-clouds-640.avif`, 8378 B
  - 863.7 → 1033.0 ms, other, `/assets/gold-star-32.png`, 1282 B

### Nachher-Diagnose (ein kalter Lauf je Seite, Chromium 159.0.8154.112, 4× CPU, Slow 4G, Loadavg 1 min 3.60–5.83 (24 Proben))

| Seite | LCP (ms) | Element / currentSrc | sizes / width×height / loading / fetchpriority | TTFB / nav responseEnd (ms) | LCP loadTime / renderTime (ms) | block. CSS | block. JS | Schriften | Preloads | Anfragen bis LCP |
| --- | ---: | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| `/` | 1076 | `picture > img` / `/assets/anton-deister-profile-320.avif` | (max-width: 640px) 180px, 220px / 560×700 / eager / high | 157.1 / 901.8 | 627.8 / 1076.0 | 0 (0 B) | 0 (0 B) | 0 (0 B; keine @font-face) | 1 | 5 |
| `/en/` | 972 | `picture > img` / `/assets/anton-deister-profile-320.avif` | (max-width: 640px) 180px, 220px / 560×700 / eager / high | 157.3 / 863.8 | 633.8 / 972.0 | 0 (0 B) | 0 (0 B) | 0 (0 B; keine @font-face) | 1 | 7 |
| `/projekte/` | 580 | `picture > img` / `/assets/faltora-studio/1.28.1/de/01-dashboard-640.avif` | (max-width: 640px) calc(100vw - 84px), (max-width: 900px) 44vw, 420px / 1920×1080 / eager / high | 154.9 / 448.1 | 480.7 / 580.0 | 0 (0 B) | 0 (0 B) | 0 (0 B; keine @font-face) | 1 | 5 |
| `/en/projects/` | 756 | `picture > img` / `/assets/faltora-studio/1.28.1/en/01-dashboard-640.avif` | (max-width: 640px) calc(100vw - 84px), (max-width: 900px) 44vw, 420px / 1920×1080 / eager / high | 157.7 / 429.6 | 668.0 / 756.0 | 0 (0 B) | 0 (0 B) | 0 (0 B; keine @font-face) | 1 | 6 |

**Nachher: Anfragen bis LCP (Start → Ende ms, Typ, Pfad, Bytes)**

- `/`:
  - 238.6 → 458.4 ms, link, `/assets/anton-deister-profile-320.avif`, 5112 B
  - 537.8 → 829.8 ms, script, `/assets/studio-gallery.js?v=c383e143cbf5`, 6638 B
  - 539.2 → 821.1 ms, script, `/assets/portfolio.js?v=1f51475201`, 5507 B
  - 540.9 → 758.8 ms, script, `/assets/night.js?v=c3212f1191`, 2150 B
  - 551.5 → 894.3 ms, css, `/assets/breeze.avif`, 10335 B
- `/en/`:
  - 246.0 → 459.6 ms, link, `/assets/anton-deister-profile-320.avif`, 5112 B
  - 543.2 → 834.6 ms, script, `/assets/studio-gallery.js?v=c383e143cbf5`, 6638 B
  - 544.5 → 819.6 ms, script, `/assets/portfolio.js?v=1f51475201`, 5507 B
  - 544.6 → 758.8 ms, script, `/assets/night.js?v=c3212f1191`, 2150 B
  - 561.4 → 886.9 ms, css, `/assets/breeze.avif`, 10335 B
  - 844.4 → 1098.0 ms, img, `/assets/faltora-studio/1.28.1/en/01-dashboard-640.avif`, 11076 B
  - 849.0 → 1088.7 ms, img, `/assets/agutroil-clouds-640.avif`, 8378 B
- `/projekte/`:
  - 199.2 → 463.2 ms, link, `/assets/faltora-studio/1.28.1/de/01-dashboard-640.avif`, 11196 B
  - 360.9 → 591.1 ms, script, `/assets/portfolio.js?v=1f51475201`, 5507 B
  - 361.2 → 577.1 ms, script, `/assets/projects-catalog.js?v=6f2b0315024b`, 3362 B
  - 370.8 → 628.0 ms, css, `/assets/breeze.avif`, 10335 B
  - 547.7 → 748.5 ms, img, `/assets/agutroil-clouds-640.avif`, 8378 B
- `/en/projects/`:
  - 229.6 → 465.3 ms, link, `/assets/faltora-studio/1.28.1/en/01-dashboard-640.avif`, 11076 B
  - 369.2 → 588.4 ms, script, `/assets/portfolio.js?v=1f51475201`, 5507 B
  - 371.1 → 577.8 ms, script, `/assets/projects-catalog.js?v=6f2b0315024b`, 3362 B
  - 382.4 → 630.8 ms, css, `/assets/breeze.avif`, 10335 B
  - 573.7 → 773.1 ms, img, `/assets/agutroil-clouds-640.avif`, 8378 B
  - 698.9 → 862.9 ms, other, `/assets/gold-star-32.png`, 1282 B


## Umsetzung

- **Inline-CSS:** Die auf den generierten Seiten verwendeten CSS-Dateien werden über `tools/site_styles.py` in der bisherigen Reihenfolge als ein `<style>`-Block eingebettet; die CSS-Quelldateien in `assets/` bleiben erhalten. Relative `url()`-Verweise werden auf `/assets/...` umgeschrieben (u. a. `breeze.avif`, `flag-gb.svg`, `clouds-illustrated.webp`, `terminal-magic.webp`). Die Quellnamen bleiben als Kommentar `/* /assets/... */` erhalten. Betroffen sind Startseite DE/EN, Projektübersicht und -details, Neuigkeiten, Changelog, Suche und alle sechs Feed-Vorschauen. Dadurch entfallen 6 bzw. 5 render-blockierende CSS-Anfragen und 53019 bzw. 32008 Bytes auf den vier untersuchten Seiten; auf `/` und `/en/` wurde auch die bisherige externe `home-overview.css` inline eingebettet.
- **LCP-Bilder:** Porträt-Preload mit `imagesrcset`/`imagesizes` auf Startseite DE/EN. Projektübersicht: `<link rel="preload" as="image">` für das erste Kartenbild, erste Karte `loading="eager" fetchpriority="high"`, alle weiteren Karten bleiben `loading="lazy"`. Projekt- und Neuigkeiten-Details behalten ihr `fetchpriority="high"` am Hero-Bild und erhalten passende Preloads. Preload-Kandidaten und `sizes` stimmen mit dem tatsächlich geladenen Bild überein.
- **JavaScript:** Alle externen Skripte bleiben `defer` und tragen zusätzlich `fetchpriority="low"`; es gibt keine blockierenden Skripte und keine Fremd-Hosts. Feed-Vorschauen bleiben scriptfrei.
- **Keine optischen Änderungen:** Es wurden keine Texte, Zahlen, Bilder, Bildformate oder Seiten geändert. Screenshots und Pixelvergleich unten belegen optische Gleichheit.
- **Cache-Header:** Es gibt keine Cache-Header-Konfiguration im Repository; GitHub Pages liefert die statischen Dateien mit seinen Standard-Headern aus. Die lokale Messung nutzt bewusst einen einfachen `ThreadingHTTPServer` ohne Cache-Header und deaktiviert den Browser-Cache über CDP. Eine Änderung der Cache-Header war daher nicht Teil dieses Pakets; die Live-Header werden nach dem Push über `check_release.py` mitgeprüft.
- **Grenzen eingehalten:** Faltora bleibt 1.35.0; `tools/faltora-freigabe.json` bleibt `abgenommen_bis: 1.35.0`. Der 1.36.0-Entwurf im Faltora-Arbeitsbaum wurde nicht gelesen oder übernommen. Keine neuen Seiten, Neuigkeiten oder Abhängigkeiten.

## Messung und Nachher-Werte

Methode: `tools/check_performance.py` startet einen lokalen Server, misst je Profil und Seite einen verworfenen Aufwärmlauf und drei Kaltläufe (Cache per CDP deaktiviert, 4× CPU, Slow 4G, 150 ms RTT, 1.6 Mbps down / 750 kbps up) und bildet den Median. Es gab keine parallele Browser- oder CI-Last durch andere Portfolio-Prüfungen. Auf dem 4-Kern-Rechner liefen während der Läufe sichtbar auch Freebuff und ein fremder PHP/Python-Testprozess; die 1-Minuten-Loadavg wurde fortlaufend notiert.

**Nachher-Diagnose (einzelner kalter Lauf, `/tmp/paw30_after_diag.json`)**: 0 blockierende CSS-Dateien (0 Bytes), 0 blockierende JS-Dateien, 0 Schriften, 1 Bild-Preload je Seite. Auf `/` und `/en/` begann das Porträt bei 238.6 bzw. 246.0 ms und endete bei 458.4 bzw. 459.6 ms; auf `/projekte/` bzw. `/en/projects/` begann das LCP-Bild bei 199.2 bzw. 229.6 ms und endete bei 463.2 bzw. 465.3 ms. Die vollständigen Rohwerte stehen oben.

**Drei-Läufe-Median der vier Seiten, unabhängig wiederholt:**

| Seite | Vorher Median (3 Läufe) | Nachher Median Lauf A (15-Routen-Lauf, Budgetbasis) | Nachher Median Lauf B (finaler gated Lauf) | Vorher → Nachher (Basis → final) |
| --- | ---: | ---: | ---: | ---: |
| `/` | 1320 ms | 900 ms (900/904/800) | 792 ms (764/820/792) | −40 % |
| `/en/` | 1284 ms | 820 ms (820/840/796) | 732 ms (708/732/776) | −43 % |
| `/projekte/` | 988 ms | 884 ms (884/800/892) | 752 ms (752/760/724) | −24 % |
| `/en/projects/` | 1032 ms | 828 ms (876/812/828) | 760 ms (760/788/584) | −26 % |

Lauf A (Desktop, 15 Routen, 14:25–14:29 Uhr) hatte 89 Lastproben mit 1-min-Loadavg 5.07–7.26; die Medians waren in allen drei Proben stabil, es gab keinen zu verwerfenden Ausreißer. Lauf B (finaler vollständiger Lauf Desktop und Mobil, 14:45–14:53 Uhr) hatte 169 Lastproben mit 1-min-Loadavg 2.23–4.23 und bestätigte die Verbesserung mit niedrigeren Medians. Beide unabhängigen Nachher-Läufe liegen deutlich unter den Budgets; die Budgets wurden aus dem höheren Lauf A abgeleitet, damit der Sicherheitsabstand nicht an einem besonders günstigen Lauf hängt.

## Budgetherkunft

Die Desktop-LCP-Obergrenzen in `tools/check_performance.py` sind nicht mehr willkürlich gesetzt. Für jede der 15 Desktop-Routen steht der gemessene Median aus Lauf A in `DESKTOP_LCP_MEDIANS_MS`. Die Grenze wird mit `derive_desktop_lcp_budget()` berechnet: **Median × 1,20, aufgerundet auf das nächste Vielfache von 50 ms**. Das sind 20 % Sicherheitsabstand für Mess- und Prozessschwankungen (drei Kaltläufe, 4× CPU, Slow 4G, lokaler Server). Keine Desktop-LCP-Grenze wurde gegenüber 1.24.0 erhöht; alle sind gleich oder niedriger. Die Tests in `tools/test_lcp_budgets.py` prüfen die Ableitung, die Rundung, die Abdeckung aller 15 Routen und dass keine frühere Grenze angehoben wurde.

| Seite | Gemessener Median (ms) | Median × 1,20 | Budget (ms) | Budget / Median |
| --- | ---: | ---: | ---: | ---: |
| `/` | 900 | 1080.0 | 1100 | 1.22× |
| `/en/` | 820 | 984.0 | 1000 | 1.22× |
| `/changelog/` | 620 | 744.0 | 750 | 1.21× |
| `/en/changelog/` | 620 | 744.0 | 750 | 1.21× |
| `/projekte/` | 884 | 1060.8 | 1100 | 1.24× |
| `/en/projects/` | 828 | 993.6 | 1000 | 1.21× |
| `/projekte/faltora/` | 852 | 1022.4 | 1050 | 1.23× |
| `/en/projects/faltora/` | 884 | 1060.8 | 1100 | 1.24× |
| `/neuigkeiten/` | 584 | 700.8 | 750 | 1.28× |
| `/en/news/` | 580 | 696.0 | 700 | 1.21× |
| `/suche/` | 532 | 638.4 | 650 | 1.22× |
| `/en/search/` | 552 | 662.4 | 700 | 1.27× |
| `/impressum.html` | 608 | 729.6 | 750 | 1.23× |
| `/legal-notice.html` | 608 | 729.6 | 750 | 1.23× |
| `/404.html` | 752 | 902.4 | 950 | 1.26× |

CLS- und Byte-Budgets sowie alle Mobil-Budgets blieben unverändert. Maximaler CLS im finalen Lauf: 0.0016 (Desktop `/projekte/`), Mobil 0.0000. Der finale lokale Lauf von `tools/check_performance.py` endete mit **Exit-Code 0** und „Leistungs-Budgets bestanden.“.

### Finaler gated Performance-Lauf (Desktop 1366×768 und Mobil 390×844)

| Seite | LCP Median Desktop | LCP Desktop min/max | Budget Desktop | CLS Desktop | TBT Desktop | Bytes Desktop | LCP Median Mobil | CLS Mobil | Bytes Mobil |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `/` | 792 | 764/820 | 1100 | 0.0000 | 16 | 166053 | 664 | 0.0000 | 151040 |
| `/en/` | 732 | 708/776 | 1000 | 0.0000 | 31 | 163713 | 648 | 0.0000 | 148700 |
| `/changelog/` | 560 | 532/604 | 750 | 0.0000 | 0 | 157426 | 528 | 0.0000 | 150979 |
| `/en/changelog/` | 560 | 552/588 | 750 | 0.0000 | 0 | 151024 | 508 | 0.0000 | 144577 |
| `/projekte/` | 752 | 724/760 | 1100 | 0.0016 | 32 | 89600 | 428 | 0.0000 | 83153 |
| `/en/projects/` | 760 | 584/788 | 1000 | 0.0011 | 21 | 89167 | 564 | 0.0000 | 82720 |
| `/projekte/faltora/` | 820 | 812/852 | 1050 | 0.0000 | 0 | 121110 | 580 | 0.0000 | 95744 |
| `/en/projects/faltora/` | 840 | 824/880 | 1100 | 0.0000 | 0 | 122649 | 560 | 0.0000 | 95227 |
| `/neuigkeiten/` | 496 | 484/600 | 750 | 0.0000 | 0 | 77706 | 468 | 0.0000 | 71259 |
| `/en/news/` | 532 | 492/564 | 700 | 0.0000 | 0 | 77176 | 444 | 0.0000 | 70729 |
| `/suche/` | 504 | 472/520 | 650 | 0.0000 | 24 | 431718 | 436 | 0.0000 | 425271 |
| `/en/search/` | 476 | 448/488 | 700 | 0.0000 | 37 | 431485 | 456 | 0.0000 | 425038 |
| `/impressum.html` | 528 | 528/532 | 750 | 0.0000 | 0 | 33448 | 532 | 0.0000 | 27001 |
| `/legal-notice.html` | 528 | 504/564 | 750 | 0.0000 | 0 | 33313 | 540 | 0.0000 | 26866 |
| `/404.html` | 700 | 684/704 | 950 | 0.0000 | 0 | 60017 | 704 | 0.0000 | 53570 |

## Prüfmatrix

Alle Prüfungen liefen nach dem finalen Builderlauf mit der zentralen Portfolio-Version aus `tools/content/portfolio-version.json`. Die Browserprüfungen nutzten echte Chromium- und Firefox-Seiten gegen einen lokalen HTTP-Server.

| Prüfung | Exit | Ergebnis / Rohwerte |
| --- | ---: | --- |
| `build_site.py --check` | 0 | 77 Nythara-Seiten erzeugt; Portfolio, Shared Layout und News aktuell |
| `build_search.py --check` | 0 | 3 Suchdateien aktuell |
| `sync_faltora.py --check` | 0 | Quelle `/home/deister/Faltora` (`f41affa`), Freigabegrenze 1.35.0, 42 Quellversionen, 53 geplante Einträge; „Keine Unterschiede.“; 0.7.0 nicht erzeugt |
| `check_versions.py` | 0 | PASS: Versionen, 60/20/20/15/16/2, strukturierte Daten und News stimmen |
| `check_version_literals.py` | 0 | PASS: keine fest verdrahteten Portfolio-Versionsliterale außerhalb der Ausnahmen |
| `check_website.py` | 0 | 320 Produktionsdateien, 9949019 Bytes, 119 HTML-Seiten, 2513 interne Referenzen, 24 Sitemap-URLs, 0 Privacy-Funde |
| `check_accessibility.py` | 0 | bestanden, 0 Befunde (statische Barrierefreiheitsprüfung) |
| `check_seo.py` | 0 | 30 Seiten, 30 eindeutige Titel/Beschreibungen, 24 indexierbare Seiten, 24 Sitemap-URLs, 14 Sprachpaare, 6 gültige Feeds |
| `check_search.py` | 0 | 170 Einträge, 186831 Bytes, 22 Suchanfragen; Chromium 159.0.8154.112 und Firefox 162.0.1 bestanden, 0 Fehler, 0 externe Requests; Suchzeiten avg 14,83 ms, max 43,6 ms, ungünstigster Wert 57,8 ms (`de:Faltora`, Grenze 250 ms) |
| `check_search_budget.py` | 0 | Ist 186831 Bytes, Grenze 260000 Bytes, Rest 73169 Bytes, 170 Einträge |
| `check_acceptance.py` | 0 | 150 Seitenbesuche (30 Seiten × 5 Breiten), 1059 interne Links, 6 gültige Feeds, 120 Feed-Einträge je Browser, 366 Tastaturlinks je Browser, 20 Galerie-Dialoge, 8 Suchanfragen, 10 No-JS-Suchen; bestanden |
| Unittests (`unittest discover -s tools -p 'test_*.py'`) | 0 | 73 Tests bestanden, davon 7 neue in `tools/test_lcp_budgets.py` |
| `check_performance.py` (voll, gated) | 0 | Desktop und Mobil, 15 Routen je Profil, 3 Kaltläufe nach Aufwärmlauf; alle LCP-, CLS- und Byte-Budgets bestanden |
| Browsermatrix Chromium + Firefox (36 Routen × 2 Viewports) | 0 | Siehe unten: 144 Besuche, 0 Fehler, 0 Überlauf |

### Browsermatrix 1600×900 und 390×844

36 Routen (30 Portfolioseiten aus `tools/check_acceptance.py` plus 6 Feed-Vorschauen), je Browser 72 Besuche:

| Browser | Routen | Viewports | Besuche | Konsolenfehler | Seitenfehler | Fehlgeschlagene Requests | HTTP ≥ 400 | Waagerechter Überlauf |
| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Chromium 159.0.8154.112 | 36 | 1600×900, 390×844 | 72 | 0 | 0 | 0 | 0 | 0 |
| Firefox 162.0.1 | 36 | 1600×900, 390×844 | 72 | 0 | 0 | 0 | 0 | 0 |

## Screenshot-Sichtung

Alle 16 Vorher-/Nachher-Paare wurden erzeugt und selbst angesehen (4 Seitentypen × 2 Sprachen × 2 Viewports = 16 Paare aus je einem Vorher- und Nachher-Bild, 32 PNGs unter `docs/abnahme/1.25.0/vorher/` und `docs/abnahme/1.25.0/nachher/`). Zusätzlich wurde jedes Paar pixelweise mit Pillow verglichen: **0 abweichende Pixel (`bbox=None`) in allen 16 Paaren**, also identische Darstellung bei 1600×900 und 390×844.

| Route | Dateien (1600×900, 390×844) | Sichtung |
| --- | --- | --- |
| `/` DE/EN | `start-de-*`, `start-en-*` | Hero, Porträt, Navigation, Sprachumschalter und Fließtext in beiden Viewports identisch; kein Überlauf |
| `/projekte/` DE/EN | `projekte-de-*`, `projekte-en-*` | Überschrift, Filter, Zähler und beide Projektkarten inkl. erster Karte identisch |
| `/changelog/` DE/EN | `changelog-de-*`, `changelog-en-*` | Changelog-Kopf, Filter, Versionszähler und Einträge identisch |
| `/suche/` DE/EN | `suche-de-*`, `suche-en-*` | Suchformular, Hinweise, Tastatur/Filter und Trefferzähler identisch |

Die Screenshots wurden mit `reduced_motion=reduce`, `networkidle` und 300 ms Nachlauf im lokalen Chromium aufgenommen. Vorher und Nachher sind visuell und pixelgenau gleich.

## Suchbudget und Dokumentation

- `docs/ABNAHME-1.25.0.md` ist in `tools/content/search-scope.json` mit `include: false` aufgenommen und nicht Teil des öffentlichen Suchindex.
- Suchindex 186831 Bytes, Grenze 260000 Bytes, Rest 73169 Bytes, 170 Einträge (unverändert gegenüber 1.24.0).

## UNGEPRÜFT

- GitHub Actions, GitHub Pages, Live-Nachmessung und `tools/check_release.py` gegen `https://agutroil.github.io`: zum Zeitpunkt dieses Commits noch nicht durchgeführt; die Prüfung folgt nach dem Push und wird im Abschlussbericht ausgewiesen.
- Produktive Cache-Header von GitHub Pages: nicht lokal messbar; keine Cache-Konfiguration im Repository geändert. Live-Prüfung siehe ausstehenden `check_release.py`-Lauf.
- Direkter Lauf in Chrome 160: lokal standen Chromium 159.0.8154.112 und Firefox 162.0.1 zur Verfügung.
- Screenreader-/Vorlesefunktion und echte Touch-Bedienung auf mobilen Geräten.
- Faltora 1.36.0: Entwurf im Faltora-Arbeitsbaum wurde nicht gelesen und nicht übernommen; Website und Freigabe bleiben bei 1.35.0.
