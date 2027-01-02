# Faltora-Freigabegrenze

Die Datei `tools/faltora-freigabe.json` hält den freigegebenen Faltora-Stand fest:
`abgenommen_bis`, `stand` und `quelle`. Der aktuelle Eintrag steht ausschließlich dort
und wird nicht in README oder Dokumentation abgeschrieben. Die Quelle in
`/home/deister/Faltora` wird vom Portfolio nur lesend gelesen und nie verändert.

`tools/sync_faltora.py` liest die Grenze. Liegt die Faltora-Quelle mit ihrer Version
oder ihrem Changelog oberhalb der Grenze, bricht der Sync mit Exitcode 1 ab, nennt die
betroffenen Versionen und schreibt nichts. Ebenso bricht er mit Exitcode 1 ab, wenn
vorhandene Portfolio-Inhalte die Grenze überschreiten. Faltora- und Portfolio-Anzeigen
auf den Seiten, in Projektseiten, strukturierten Daten, Feeds, Suchindex und Sitemap
werden aus den zentralen Inhalten erzeugt.

## Wer die Grenze hebt

Nur Anton Deister oder der Maintainer des Portfolios hebt die Grenze nach einer
Abnahme an. Der Sync selbst erhöht die Grenze nie und übernimmt keine Version
oberhalb der Grenze automatisch. Nach einer Anhebung wird die Datei bewusst
geändert, die neue Version redaktionell auf Deutsch und Englisch geprüft und als
`reviewed` markiert.

## Ablauf nach einer Anhebung

1. `tools/faltora-freigabe.json` auf die abgenommene Version und das Datum setzen.
2. `python3 tools/sync_faltora.py --check` und danach `--apply` ausführen.
3. Neue Einträge in `tools/content/changelog.json` und `tools/content/versions.json`
   auf Deutsch und Englisch prüfen und `reviewed` setzen. `tools/sync_faltora.py --apply`
   setzt aus derselben Quelle nur Quellenfelder in `projects.json` und `seo.json`:
   Faltora-Version, Datum, `lastModified`, `Faltora <Version>`- und Datumsangaben
   in Status/Links, Changelog-Anker sowie Version/Anzahl im Changelog-SEO.
   Redaktionelle Texte, Screenshots, News und andere SEO-Seiten bleiben unverändert.
   `--check` meldet „Keine Unterschiede.“; ein zweiter Lauf ändert nichts. Keine
   Werte von Hand in erzeugte Seiten eintragen.
4. `python3 tools/build_site.py` und `python3 tools/build_search.py` neu bauen.
5. `build_site.py --check`, `build_search.py --check`, Unit-Tests, `check_website.py`,
   `check_seo.py`, `check_versions.py`, `check_version_literals.py`,
   `check_search_budget.py`, `check_accessibility.py`, `check_night.py`,
   `check_performance.py`, `check_search.py`, `check_acceptance.py` und
   `sync_faltora.py --check` prüfen. `tools/check_version_literals.py` verbietet
   fest geschriebene Portfolio-Versionsnummern außerhalb der klaren Ausnahmen
   (Changelog-/Produkthistorie, Testdateien, Messartefakte) und läuft zusätzlich in
   `check_versions.py` sowie im Workflow „Portfolio checks“ mit.
6. Gesamtabnahme ausführen, committen und auf `main` pushen. Danach prüft
   `python3 tools/check_release.py --wait-seconds 120 --json release.json --html release.html`
   live HTTP-Status und Byte-Größen, den 404-Fall, Portfolio- und Faltora-Version,
   0 Treffer der gesperrten Folgeversion und `check_search.py --live`; ohne Netz
   Exitcode 1. Vorlesehilfen, echte Geräte und Safari bleiben manuelle Prüfpunkte
   nach [PRUEFPROTOKOLL.md](PRUEFPROTOKOLL.md); sie werden nicht als automatisch
   bestanden gemeldet.

Keine Suchmaschinen-Einreichung und keine DNS- oder Domain-Änderung ohne
ausdrückliche Freigabe.
