# Agutroil – Portfolio

Persönliches Portfolio von **Anton Deister (Agutroil)**: Web- und Spieleentwicklung, Linux und das CMS-Projekt **Faltora**. Die Website wird als statische Seite für GitHub Pages aus diesem Repository gebaut.

**Aktueller Stand:** Die gültigen Versionen und Kennzahlen werden aus den zentralen Dateien in `tools/content/` erzeugt und von den Prüfungen abgeglichen; die Website zeigt sie auf Deutsch und Englisch.

## Bereiche

- **Startseite** (`/` und `/en/`): Über mich, Projekte, Faltora mit Screenshots, Technologien, KI-Workflow und FAQ.
- **Faltora**: aktueller Prototyp mit 60 Vorlagen aus 20 Branchen, 20 Farbstilen, 15 Designfamilien, 16 Modulen und 2 Sprachen; Version, Changelog und Funktionsstand kommen aus dem zentralen Faltora-Abgleich.
- **Suche**: Website-Suche unter `/suche/` und `/en/search/` mit statischem Index, Umlaut- und ß-Normalisierung, JavaScript-Treffern, Filtern nach Sprache, Bereich und Typ, teilbarem URL-Zustand, Tastaturkürzeln (`/` oder `Strg+K`, `Esc`, Pfeiltasten, `Enter`), aufklappbarer Tastaturhilfe direkt bei der Suche, getrennt lesbaren Filterzählern für Vorlesehilfen, vollständigem Index ohne JavaScript und Verweis im Footer aller Seiten; die Suche wird in Chromium und Firefox sowie mit Ausgabe der Vorlesehilfe-Struktur (Rollen, Namen) geprüft.
- **Neuigkeiten**: Archiv unter `/neuigkeiten/` und `/en/news/` mit Meldungen auf Deutsch und Englisch.
- **Rechtliches**: Impressum, Datenschutz, Legal notice und Privacy notice mit gemeinsamem Footer.
- **Werkzeuge**: Generator, Inhalts- und Versionsprüfung unter `tools/` (`tools/content/` mit den gepflegten JSON-Dateien).

Die Inhalte für Versionen, Kennzahlen, Funktionen, Neuigkeiten, Changelog, Meilensteine und Roadmap liegen zentral in `tools/content/`. `tools/site_content.py` lädt und validiert sie, `tools/check_versions.py` prüft Anzeigen, strukturierte Daten und JSON.

## Lokal bauen und prüfen

```sh
python3 tools/build_site.py
python3 tools/build_search.py --check
python3 tools/check_search_budget.py
python3 tools/sync_faltora.py --check
python3 tools/check_versions.py
python3 tools/check_version_literals.py
python3 tools/check_website.py
python3 tools/check_seo.py
python3 tools/check_accessibility.py
python3 tools/check_search.py   # Chromium und Firefox, jeweils eigener Abschnitt/Exitcode
python3 tools/check_release.py --json release.json --html release.html --wait-seconds 120
TEST_CHROME=/usr/bin/google-chrome python3 tools/check_performance.py --json /tmp/performance.json
TEST_CHROME=/usr/bin/google-chrome python3 tools/check_acceptance.py
python3 -m unittest discover -s tools -p 'test_*.py'
```

Aufbau, Indexfelder, Normalisierung, Obergrenzen und die Prüfung der Suche stehen in [docs/website-search.md](docs/website-search.md). Manuelle Prüfschritte für Vorlesehilfen, Tastatur, echte Geräte und Safari stehen in [docs/PRUEFPROTOKOLL.md](docs/PRUEFPROTOKOLL.md); diese Punkte bleiben bis zur eigenen Durchführung UNGEPRÜFT.

Messberichte: `--json` (Suche), `--report` (Leistung) und `--json/--html` (Live-Nachprüfung) schreiben JSON und HTML; Artefakt `paw-messwerte-<laufnummer>` 14 Tage im Workflow `Portfolio checks`, auch bei Fehlschlag. Felder in [docs/website-search.md](docs/website-search.md).

## Leistung, Bilder und Layoutstabilität

`tools/check_performance.py` misst jede repräsentative Route mit 4× CPU-Drosselung und Slow 4G (1,6 Mbit/s abwärts, 750 kbit/s aufwärts, 150 ms RTT), deaktiviertem Cache und je Seite einem frischen Browserkontext. Es läuft standardmäßig für Desktop (1366×768) und Mobil (390×844). Auf jeder Route gilt eine harte CLS-Grenze von ≤ 0,10; die bisherigen Desktop-Budgets bleiben unverändert, für Mobil gelten zusätzlich harte LCP-Grenzen aus `MOBILE_BUDGETS`.

Startseiten- und Galeriebilder liefern AVIF/WebP mit Rückfall und vollständigem `srcset`/`sizes`; Bilder unterhalb des sichtbaren Bereichs sind `loading="lazy"` und `decoding="async"`, `fetchpriority="high"` trägt nur das sichtbare LCP-Bild. Breite und Höhe bzw. `aspect-ratio` reservieren den Platz vor dem Laden, Filterformulare stehen sofort im HTML und werden nicht nachträglich eingeblendet. Der Galerie-Dialog lädt passende Bildgrößen statt pauschal des Originals. Es gibt keine externen Schriften oder Schriftdateien; die Systemschriften und das Caching bleiben unverändert. Messverfahren und Grenzen stehen in [docs/website-quality.md](docs/website-quality.md).

## Faltora-Abgleich

`tools/sync_faltora.py` liest den lokalen Faltora-Klon unter `/home/deister/Faltora` (`core/version.php`, `docs/CHANGELOG.md`, `docs/PROJECT_STATUS.md`, `docs/DEVELOPMENT_LOG.md`). Bei einem Git-Klon gilt der committete Stand `HEAD`; uncommittete Arbeit wird nicht übernommen, `--worktree` liest den Arbeitsstand. Es gibt keinen Netz- oder GitHub-Zugriff und Faltora wird nur gelesen.

```sh
python3 tools/sync_faltora.py --check      # Standard: nur Unterschiede, Exit 1 bei Änderungen oder fehlendem Pflichtbeleg
python3 tools/sync_faltora.py --apply      # schreibt versions/changelog und die Quellenfelder in projects/seo
```

Der Abgleich startet nach einem abgenommenen Faltora-Schritt durch einen Entwickler oder Anton selbst. Die Freigabegrenze steht in `tools/faltora-freigabe.json`; der Sync liest sie nur und weist die Quelle oder Inhalte oberhalb der Grenze mit Exitcode 1 ab, ohne etwas zu schreiben. Wer die Grenze hebt und was danach neu gebaut und geprüft werden muss, steht in [docs/website-release.md](docs/website-release.md). Neue Versionen werden nur mit Changelog-Eintrag ergänzt; Lücken, doppelte Versionen und Versionen ohne Beleg werden als offene Punkte gemeldet und nicht erfunden. Vorhandene redaktionell geprüfte Einträge (`"reviewed": true`) werden nie überschrieben. Neue Einträge sind Entwürfe (`"reviewed": false`), Deutsch und Englisch werden lokal erzeugt; die englische Fassung wird vor Veröffentlichung geprüft und bei Bedarf redaktionell überarbeitet. Neuigkeiten werden weder erzeugt noch geändert. Zusätzlich setzt der Abgleich in `tools/content/projects.json` und `tools/content/seo.json` nur Quellenfelder: Faltora-Version, Datum, `lastModified`, `Faltora <Version>`- und Datumsangaben in Status/Links, Changelog-Anker sowie Version/Anzahl im Changelog-SEO. Redaktionelle Texte, Screenshots, News und andere SEO-Seiten bleiben unverändert. `--check` meldet nach `--apply` „Keine Unterschiede.“; ein zweiter Lauf ändert nichts. Fehlt die Quelle, endet der Lauf mit klarer Fehlermeldung und Exitcode 1. Danach `tools/build_site.py` ausführen, prüfen, committen und auf `main` pushen.

## Screenshots

<details>
<summary><strong>Faltora Studio 1.28.1 · 18 Screenshots (Deutsch 9, Englisch 9)</strong></summary>

### Deutsch (9)

<details>
<summary>1 · Dashboard · Faltora Studio 1.28.1</summary>

![Dashboard: Schnellstart, letzte Sicherung, Entwürfe und Telefonnummer von Salon Lotte](./assets/faltora-studio/1.28.1/de/01-dashboard.webp)

</details>

<details>
<summary>2 · Seiteneditor · Faltora Studio 1.28.1</summary>

![Seiteneditor: Werkzeuge zum Verschieben, Duplizieren und Ausblenden des Kopfbereichs](./assets/faltora-studio/1.28.1/de/02-editor.webp)

</details>

<details>
<summary>3 · Live-Vorschau · Faltora Studio 1.28.1</summary>

![Live-Vorschau: Firmenname und Überschrift neben der Live-Vorschau von Salon Lotte](./assets/faltora-studio/1.28.1/de/03-live-vorschau.webp)

</details>

<details>
<summary>4 · Medienverwaltung · Faltora Studio 1.28.1</summary>

![Medienverwaltung: Bild mit zweisprachigem Alternativtext, Fokuspunkt und Zuschnitt](./assets/faltora-studio/1.28.1/de/04-medienverwaltung.webp)

</details>

<details>
<summary>5 · Designauswahl · Faltora Studio 1.28.1</summary>

![Designauswahl: Auswahl von Layout, Farbwelt und Sprache für Salon Lotte](./assets/faltora-studio/1.28.1/de/05-designauswahl.webp)

</details>

<details>
<summary>6 · Module · Faltora Studio 1.28.1</summary>

![Module: 16 aktive Module und Einstellungen für Leistungen und Preise](./assets/faltora-studio/1.28.1/de/06-module.webp)

</details>

<details>
<summary>7 · Startseite · Faltora Studio 1.28.1</summary>

![Startseite: Startseite von Salon Lotte mit Titelbild und der Schaltfläche „Termin anfragen“](./assets/faltora-studio/1.28.1/de/07-startseite.webp)

</details>

<details>
<summary>8 · Anfrage-Postfach · Faltora Studio 1.28.1</summary>

![Anfrage-Postfach: Terminanfrage mit Statusfeld und Platz für eine interne Notiz](./assets/faltora-studio/1.28.1/de/08-anfrage-postfach.webp)

</details>

<details>
<summary>9 · Versionsverlauf · Faltora Studio 1.28.1</summary>

![Versionsverlauf: Veröffentlichte Änderungen der Telefonnummer im Versionsverlauf](./assets/faltora-studio/1.28.1/de/09-verlauf.webp)

</details>

### English (9)

<details>
<summary>1 · Dashboard · Faltora Studio 1.28.1</summary>

![Dashboard: quick start, last backup, drafts and phone number for Salon Lotte](./assets/faltora-studio/1.28.1/en/01-dashboard.webp)

</details>

<details>
<summary>2 · Page editor · Faltora Studio 1.28.1</summary>

![Page editor: controls to move, duplicate or hide the hero section](./assets/faltora-studio/1.28.1/en/02-editor.webp)

</details>

<details>
<summary>3 · Live preview · Faltora Studio 1.28.1</summary>

![Live preview: company name and headline beside the live preview of Salon Lotte](./assets/faltora-studio/1.28.1/en/03-live-vorschau.webp)

</details>

<details>
<summary>4 · Media library · Faltora Studio 1.28.1</summary>

![Media library: image with bilingual alt text, focal point and crop settings](./assets/faltora-studio/1.28.1/en/04-medienverwaltung.webp)

</details>

<details>
<summary>5 · Design selection · Faltora Studio 1.28.1</summary>

![Design selection: layout, colour palette and language selection for Salon Lotte](./assets/faltora-studio/1.28.1/en/05-designauswahl.webp)

</details>

<details>
<summary>6 · Modules · Faltora Studio 1.28.1</summary>

![Modules: 16 active modules and settings for services and prices](./assets/faltora-studio/1.28.1/en/06-module.webp)

</details>

<details>
<summary>7 · Homepage · Faltora Studio 1.28.1</summary>

![Homepage: Salon Lotte homepage with a hero image and a Request an appointment button](./assets/faltora-studio/1.28.1/en/07-startseite.webp)

</details>

<details>
<summary>8 · Request inbox · Faltora Studio 1.28.1</summary>

![Request inbox: appointment request with status and a field for an internal note](./assets/faltora-studio/1.28.1/en/08-anfrage-postfach.webp)

</details>

<details>
<summary>9 · Revision history · Faltora Studio 1.28.1</summary>

![Revision history: published phone number changes in the revision history](./assets/faltora-studio/1.28.1/en/09-verlauf.webp)

</details>

</details>
