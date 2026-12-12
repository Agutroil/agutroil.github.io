# Agutroil – persönliche Website

Dieses Repository veröffentlicht die persönliche Website von **Anton Deister · Agutroil** über GitHub Pages.

**Live-Website:** https://agutroil.github.io/
**Aktuelles Projekt:** https://agutroil.github.io/Mitternacht/
**MITTERNACHT Welt-Codex:** https://agutroil.github.io/Mitternacht/database/

## Aktuelle Projektpräsentation

Die Website stellt **MITTERNACHT** als aktuelles privates Fantasy-MMORPG-Projekt vor. Es befindet sich im frühen konzeptionellen und technischen Aufbau; eine öffentliche spielbare Version gibt es derzeit nicht.

Die Präsentation umfasst:
- eine zusammenhängende Fantasy-Open-World in 3D mit animierten 2D-8-Way-Sprites als Zielbild;
- die Fraktionen Morgenbund (Mensch) und Aschenklan (Orc);
- acht Klassen, die für beide Fraktionen vorgesehen sind;
- die geplanten Startgebiete Silberquell und Aschenmark;
- die geplanten Dungeons Gruft der Dämmerung und Glutklamm;
- technische Leitlinien zu Godot, GDScript, optionalem C++ via GDExtension, Multiplayer und Hardwarefreundlichkeit.

Der öffentliche Codex enthält ausschließlich die bisher festgelegten Konzeptdaten. Er ist ausdrücklich kein Live-Export aus einem spielbaren Build.

## Ablösung von Nythara

Nythara wird nicht weiterentwickelt und ist kein aktuelles Projekt mehr. Die früheren Einstiegsadressen leiten auf MITTERNACHT um:

- /Nythara/ → /Mitternacht/
- /Nythara/database/ → /Mitternacht/database/
- frühere Codex-Unterseiten → /Mitternacht/database/

Die alten Nythara-Seiten und Spiel-Assets werden nicht mehr über GitHub Pages ausgeliefert. Die historischen Quelldateien bleiben im Repository als interne Archivgrundlage erhalten und können bei Bedarf später separat entfernt werden.

## Website-Technik

Die Website besteht aus statischem HTML, CSS, JavaScript und SVG. Sie verwendet keine Laufzeit-Frameworks und keine externen Tracking-Skripte.

Wichtige Pfade:

| Bereich | Pfad |
| --- | --- |
| Portfolio-Vorlagen | tools/templates/ |
| Portfolio-Generator | tools/build_site.py |
| MITTERNACHT-Projektseite | Mitternacht/index.html |
| MITTERNACHT-Codex | Mitternacht/database/ |
| öffentliche Konzeptdaten | Mitternacht/database/world.json |
| Website-Prüfungen | tools/check_website.py |
| automatisierte Tests | tools/test_*.py |
| Pages-Konfiguration | _config.yml |

## Lokale Prüfung

Voraussetzungen: Python 3.12 und Node.js 22.

```bash
python3 tools/build_site.py
python3 tools/build_site.py --check
python3 -m unittest discover -s tools -p 'test_*.py'
python3 tools/nythara_previews.py
python3 tools/check_website.py
git diff --check
```

Der Generator tools/build_nythara_pages.py bleibt vorerst als technischer Archivierer für historische Datensätze erhalten. Die früheren Nythara-Routen sind Weiterleitungen und werden nicht in die Sitemap aufgenommen.

## Veröffentlichung

GitHub Actions führt auf Pull Requests und Änderungen an main die Generator-, Test-, Asset- und Integritätsprüfungen aus. GitHub Pages veröffentlicht die freigegebenen Dateien aus main.
