# Abnahme 1.21.0: Mobile Startseite 390x844

- Datum: 2027-01-02
- Paket: P-AW25
- Zielversion: 1.21.0
- Prüfklasse: lokaler Build mit Chromium, Ansicht 390x844 CSS-Pixel, JSON-Datei
  Geräteskalierung 1, reduzierte Bewegung.
- Sprachen: Deutsch `/` und Englisch `/en/`.

## Screenshot-Nachweis

Alle Bilder liegen unter `docs/abnahme/1.21.0/`.

| Datei | Was das Bild zeigt |
| --- | --- |
| `mobile-start-de-390x844.png` | Ganze deutsche Startseite, 390x9368 Pixel. Hero, ovales Porträt, Faltora-Karte, alle Bereiche und Fuß. |
| `mobile-start-en-390x844.png` | Ganze englische Startseite, 390x9037 Pixel. Gleiche Abschnitte in englischer Sprache. |
| `mobile-portrait-de-390x844.png` | Ausschnitt mit Porträtrahmen, 7-Pixel-Ring und rundem Bild. |
| `mobile-portrait-en-390x844.png` | Englischer Ausschnitt mit demselben Porträtrahmen. |
| `mobile-faltora-detail-de-390x844.png` | Faltora-Karte geschlossen, 366x832 Pixel. Karte, zwei helle Kästen, Knopf, Logo, Status und Hinweis. |
| `mobile-faltora-detail-en-390x844.png` | Englische Faltora-Karte geschlossen, 366x806 Pixel. |

## Messwerte am Build

| Prüfung | Deutsch | Englisch |
| --- | --- | --- |
| Horizontaler Überlauf | nein, `scrollWidth` 390 gleich `innerWidth` 390 | nein, `scrollWidth` 390 gleich `innerWidth` 390 |
| Überlauf nach dem Öffnen aller `details` | nein | nein |
| Faltora-Karte im Viewport | links 11,7, rechts 378,3 | links 11,7, rechts 378,3 |
| Faltora Studio und Funktionen und Kosten | links 28,7, rechts 361,3 | links 28,7, rechts 361,3 |
| Porträt | 208 x 256,5 Pixel, `border-radius: 50%`, links 91, rechts 299 | 208 x 256,5 Pixel, `border-radius: 50%`, links 91, rechts 299 |
| Projektknopf | links 28,7, rechts 251,3, Höhe 47,1 Pixel | links 28,7, rechts 171,6, Höhe 47,1 Pixel |
| Abstand Knopf zu Faltora-Logo | 16 Pixel | 16 Pixel |
| Elemente außerhalb des Viewports | keine | keine |

Zusätzlich hat `tools/check_accessibility.py` am Build gemessen: Porträtrahmen,
`picture` und `img` haben `border-radius: 50%`, der Rahmen hat 7 Pixel Polsterung
auf Weiß, die Ecke ist nicht rechteckig und der weiße Ring hat 5,43 zu 1
(deutsch) beziehungsweise 5,52 zu 1 (englisch) Kontrast zum Bild. Alle 24
`details` je Startseite haben geöffnet und geschlossen mindestens 4,5 zu 1 auf
ihrem hellen Grund; der kleinste Wert über alle Messungen ist 6,31 zu 1.

## Ergebnis

Die mobile Darstellung bei 390x844 ist in beiden Sprachen ohne Überlauf und mit
sauberer Karte, hellen Kästen, ovalem Porträt und Knopf abgenommen. Die Bilder
wurden aus dem lokalen Build mit Version 1.21.0 erzeugt.
