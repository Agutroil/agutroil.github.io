# Agutroil – persönliche Entwickler-Website

Diese Website präsentiert **Anton Deister · Agutroil** als Entwickler.

**Live-Website:** https://agutroil.github.io/
**GitHub-Profil:** https://github.com/Agutroil

## Ziel der Website

Die Website ist eine persönliche Vorstellungsseite mit Informationen zum Entwickler, ausgewählten Technologien, Arbeitsweise und öffentlichen Projektbereichen.

Nicht veröffentlichte Projektinhalte, interne Entwicklungsstände und private technische Details gehören ausdrücklich nicht in diese öffentliche Dokumentation.

## Website-Technik

Die Website basiert auf statischem HTML, CSS, JavaScript und SVG und wird über GitHub Pages veröffentlicht. Es werden keine externen Tracking-Skripte benötigt.

## Lokale Prüfungen

Voraussetzungen: Python 3.12 und Node.js 22.

    python3 tools/build_site.py
    python3 tools/build_site.py --check
    python3 -m unittest discover -s tools -p 'test_*.py'
    python3 tools/check_website.py
    git diff --check

GitHub Actions führt die vorgesehenen Prüfungen bei Änderungen und Pull Requests aus. Die Veröffentlichung erfolgt nach Freigabe über den Standardbranch main.
