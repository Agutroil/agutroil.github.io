# Faltora-Freigabegrenze

Die Datei `tools/faltora-freigabe.json` hält den freigegebenen Faltora-Stand fest:
`abgenommen_bis`, `stand` und `quelle`. Der aktuelle Eintrag lautet 1.32.0 mit Stand
2027-01-02. Die Quelle in `/home/deister/Faltora` wird vom Portfolio nur lesend
gelesen und nie verändert.

`tools/sync_faltora.py` liest die Grenze und schneidet alle Versionen oberhalb davon ab:
Changelog, Versionen, Anzeigen, Faltora-Projektseite, strukturierte Daten, Feeds und
Suchindex. Wenn vorhandene Portfolio-Inhalte die Grenze überschreiten, bricht der
Sync mit Exitcode 1 ab und schreibt nichts.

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
   auf Deutsch und Englisch prüfen, `reviewed` setzen und Projektversion sowie
   Changelog-Texte in `tools/content/projects.json` und `tools/content/seo.json`
   angleichen.
4. `python3 tools/build_site.py` und `python3 tools/build_search.py` neu bauen.
5. `build_site.py --check`, `build_search.py --check`, alle Unit-Tests,
   `check_website.py`, `check_seo.py`, `check_versions.py`,
   `check_accessibility.py`, `check_night.py`, `check_performance.py`,
   `check_search.py`, `check_acceptance.py` und `sync_faltora.py --check` prüfen.
6. Die Gesamtabnahme über alle Seiten und Größen ausführen, committen und auf
   `main` pushen.

Keine Suchmaschinen-Einreichung und keine DNS- oder Domain-Änderung ohne
ausdrückliche Freigabe.
