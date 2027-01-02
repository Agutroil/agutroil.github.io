# Prüfprotokoll: Vorlesehilfen, Tastatur, echte Geräte und Safari

**Stand:** 2027-01-02 · **Status aller Punkte:** UNGEPRÜFT

Dieses Protokoll ist eine kurze Anleitung für eine Person ohne Fachwissen. Es enthält
keine Prüfergebnisse und ersetzt keine Prüfung. Jedes Abhakfeld bleibt leer und wird
erst nach der eigenen Prüfung ausgefüllt. Ein Fehler wird mit Gerät, Programm,
Browser, Datum und einer kurzen Beschreibung notiert.

Geprüft wird die veröffentlichte Seite `https://agutroil.github.io/`; die englische
Fassung ist unter `/en/` erreichbar. Vor der Prüfung die Seite frisch laden
(`Strg+R`, auf dem Mac `Cmd+R`) und die Bildschirmhelligkeit bzw. Lautstärke
einstellen.

## 1. NVDA unter Windows

NVDA ist eine kostenlose Vorlesehilfe für Windows. Vorher installieren und starten;
Kopfhörer oder Lautsprecher müssen hörbar sein.

| Nr. | Öffnen | Tun | Richtig | Fehler | Abgehakt |
|---|---|---|---|---|---|
| N1 | Firefox oder Chrome unter Windows, `https://agutroil.github.io/` | NVDA starten, Fenster anklicken, `Strg+Pos1` drücken und zuhören | NVDA liest Seitentitel und Überschrift auf Deutsch vor; die Stimme wechselt nicht unerwartet die Sprache | Keine Sprachausgabe, unverständliche Sprache oder falsche Sprache | [ ] |
| N2 | gleiche Seite | Mit `Tab` durch die ersten Bedienelemente gehen, dann `H` und `1`/`2` für Überschriften drücken, Menü mit `Enter` öffnen und mit `Esc` schließen | Der Sprunglink „Zum Inhalt“ kommt zuerst; jeder Link und jeder Knopf hat einen Namen; Überschriften ergeben einen sinnvollen Aufbau; Menü lässt sich öffnen und schließen | Namenlose Links/Knöpfe, springende Reihenfolge, Fokus ist nicht zu erkennen oder bleibt im Menü hängen | [ ] |
| N3 | `/suche/` auf derselben Seite | `/` drücken, `Faltora` tippen, mit Pfeiltaste nach unten einen Treffer wählen, `Enter` drücken, danach `Esc` | Cursor springt ins Suchfeld; Trefferzahl und Treffer werden verständlich vorgelesen; `Enter` öffnet den Treffer; `Esc` leert und schließt die Vorschläge | Suchfeld wird nicht angesprungen, Treffer werden nicht vorgelesen oder die Seite bleibt nach `Esc` gesperrt | [ ] |
| N4 | `/projekte/faltora/` | Zu den Screenshots tabben, ein Bild mit `Enter` öffnen, mit `Tab` durch die Bildknöpfe gehen, mit `Esc` schließen | Bildbeschreibung und Knöpfe heißen „Schließen“, „Voriges Bild“, „Nächstes Bild“ usw.; nach dem Schließen steht der Fokus wieder beim Bild | Bild ohne Beschreibung, unbenannte Knöpfe, Fokus landet hinter dem Dialog oder die Seite lässt sich nicht weiter bedienen | [ ] |

## 2. Orca unter Linux

Orca ist die Vorlesehilfe des Linux-Desktops. Orca starten (meist über
Einstellungen → Barrierefreiheit oder Befehl `orca`) und Firefox öffnen.

| Nr. | Öffnen | Tun | Richtig | Fehler | Abgehakt |
|---|---|---|---|---|---|
| O1 | Firefox unter Linux, `https://agutroil.github.io/` | Orca starten, Fenster fokussieren, `Strg+Pos1` drücken und die Seite anhören | Titel, Überschrift und Absätze werden auf Deutsch und ohne Stocken vorgelesen | Keine Ausgabe, abgeschnittene Sätze oder falsche Sprache | [ ] |
| O2 | gleiche Seite | Mit `Tab` durch die Kopfzeile gehen, Menü per `Enter` öffnen und mit `Esc` schließen, dann mit `H` die Überschriften durchgehen | Alle Bedienelemente werden benannt; Fokus ist sichtbar; Menü und Überschriften sind in sinnvoller Reihenfolge | Unbenannte Elemente, unsichtbarer Fokus, Durcheinander in der Reihenfolge | [ ] |
| O3 | `/suche/` | `/` drücken, `Faltora` eintippen, mit Pfeiltaste und `Enter` einen Treffer öffnen, danach `Esc` drücken | Suchfeld wird angesprungen; Treffer und Filterzähler werden klar vorgelesen; Navigation per Tastatur funktioniert | Fokus bleibt weg, Zähler werden unverständlich vorgelesen oder Treffer lassen sich nicht öffnen | [ ] |
| O4 | `/en/search/` | Wie O3 vorgehen, aber auf der englischen Suchseite | Englische Beschriftungen und Treffer werden auf Englisch vorgelesen; die Suche funktioniert genauso | Englische Seite liest Deutsch oder Suchfeld/Bedienung fehlt | [ ] |

## 3. VoiceOver unter macOS mit Safari

VoiceOver ist auf dem Mac eingebaut. Safari öffnen, dann VoiceOver mit `Cmd+F5`
starten (falls gefragt, bestätigen). Die Tastenkürzel nutzen die VoiceOver-Taste
`VO` = `Strg` + `Wahl` (Option).

| Nr. | Öffnen | Tun | Richtig | Fehler | Abgehakt |
|---|---|---|---|---|---|
| V1 | Safari auf dem Mac, `https://agutroil.github.io/` | `VO`+`Pfeil rechts` drücken und die Seite lesen lassen; mit `VO`+`U` das Rotor-Menü öffnen und „Überschriften“ wählen | Seitentitel und Überschriften erscheinen im Rotor; die Sprache ist Deutsch; die Reihenfolge ist verständlich | Rotor bleibt leer, Sprache ist falsch oder Seitenteile werden übersprungen | [ ] |
| V2 | gleiche Seite | Mit `Tab` durch Links und Knöpfe gehen, Menü mit `VO`+`Leertaste` öffnen und schließen, dann `/suche/` öffnen und `/`, `Faltora`, Pfeiltaste, `Enter`, `Esc` nutzen | Jedes Element hat einen Namen; Menü und Suche lassen sich ohne Maus bedienen; Treffer werden genannt | Namenlose Elemente, Menü nicht bedienbar, Suchfeld nicht erreichbar oder Falle beim Fokus | [ ] |
| V3 | `/en/` und `/en/search/` | Wie V1 und V2 auf der englischen Fassung vorgehen | Alle Texte und Bedienelemente werden auf Englisch vorgelesen | Deutsche Ausgabe auf der englischen Seite oder fehlende Beschriftungen | [ ] |
| V4 | `/projekte/faltora/` | Zu einem Screenshot navigieren, mit `VO`+`Leertaste` öffnen, die Bildknöpfe prüfen, mit `Esc` schließen | Dialog und Bildbeschreibung werden angesagt; Schließen setzt den Fokus zurück | Dialog wird nicht angesagt, Knöpfe sind unbenannt oder Fokus geht verloren | [ ] |

## 4. Reine Tastaturbedienung ohne Maus

Maus und Touchpad nicht benutzen; nur Tastatur. Browserfenster vorher anklicken.

| Nr. | Öffnen | Tun | Richtig | Fehler | Abgehakt |
|---|---|---|---|---|---|
| T1 | `/` im Browser | `Tab` drücken; mit `Enter` dem Sprunglink folgen; danach weiter mit `Tab` durch die Kopfzeile gehen; Menü mit `Enter` öffnen und mit `Esc` schließen | Erstes Element ist „Zum Inhalt“; Fokus ist überall deutlich sichtbar; Menü lässt sich öffnen und schließen; kein Fokusverlust | Kein sichtbarer Fokus, Sprunglink fehlt, Menü nicht bedienbar oder Fokus bleibt hängen | [ ] |
| T2 | `/suche/` | `/` drücken, `Faltora` tippen, mit Pfeiltaste nach unten wählen, `Enter` drücken, zurück zur Suche wechseln, `Esc` drücken; danach Filter mit `Tab` und `Leertaste` setzen | Suchfeld wird fokussiert; Vorschläge sind mit Pfeiltasten wählbar; `Enter` öffnet; `Esc` leert/schließt; Filter sind per Tastatur setzbar | Tastenkürzel wirkungslos, Fokus nicht sichtbar, Vorschläge nicht erreichbar oder Filter nicht bedienbar | [ ] |
| T3 | `/projekte/faltora/` | Mit `Tab` zum ersten Screenshot gehen, `Enter` drücken, im Dialog mit `Tab` die Knöpfe prüfen, `Esc` drücken | Dialog öffnet sich; alle Knöpfe sind per `Tab` erreichbar; `Esc` schließt; Fokus kehrt zum auslösenden Bild zurück | Dialog nicht erreichbar, Fokus wandert hinter den Dialog oder `Esc` schließt nicht | [ ] |
| T4 | `/en/` und `/en/search/` | Die Schritte T1 bis T2 auf der englischen Fassung wiederholen | Bedienung und Kürzel funktionieren genauso; Beschriftungen sind Englisch | Abweichendes Verhalten oder deutsche Beschriftungen auf der englischen Seite | [ ] |

## 5. Echtes Gerät: 390 × 844 (Smartphone, Hochformat)

Auf einem echten Smartphone mit 390 × 844 CSS-Pixeln (z. B. iPhone 12/13/14)
im Hochformat prüfen, nicht nur in einer Browser-Vorschau.

| Nr. | Öffnen | Tun | Richtig | Fehler | Abgehakt |
|---|---|---|---|---|---|
| M1 | Smartphone-Browser, `https://agutroil.github.io/` | Seite laden, langsam nach unten wischen, Menüknopf antippen und wieder schließen | Kein seitliches Verschieben; Text, Bilder, Projektkarten, Kennzahlen und zwei Neuigkeiten sind vollständig sichtbar; Menü öffnet und schließt per Tippen | Seitliches Scrollen, abgeschnittener Text, überlappende Elemente, Menü nicht bedienbar oder winzige Knöpfe | [ ] |
| M2 | `/projekte/faltora/` | Zur Screenshot-Galerie scrollen, ein Bild antippen, schließen, nächstes Bild antippen | Bilder passen in die Breite; Galerie öffnet und schließt per Tippen; kein seitliches Scrollen; Text bleibt lesbar | Bilder überlaufen, Dialog lässt sich nicht schließen oder Seite scrollt seitlich | [ ] |
| M3 | `/suche/` | Suchbegriff `Faltora` eintippen, ein Ergebnis antippen, Filter öffnen und schließen, ohne JavaScript-Seite weiter unten prüfen | Tastatur verdeckt das Suchfeld nicht dauerhaft; Treffer sind antippbar; Filter und Index sind ohne seitliches Scrollen nutzbar | Suchfeld verdeckt, Treffer nicht antippbar, Filter unbedienbar oder Inhalt läuft aus dem Bild | [ ] |
| M4 | `/en/` und `/en/search/` | M1 bis M3 auf der englischen Fassung wiederholen | Gleiches Verhalten, alle sichtbaren Texte auf Englisch | Überlauf, fehlende Übersetzung oder abweichende Bedienung | [ ] |

## 6. Echtes Gerät: 1366 × 768 (Notebook/Desktop)

Auf einem echten Bildschirm mit 1366 × 768 Pixeln, Browserfenster maximiert,
Zoom auf 100 % (`Strg+0`, auf dem Mac `Cmd+0`).

| Nr. | Öffnen | Tun | Richtig | Fehler | Abgehakt |
|---|---|---|---|---|---|
| D1 | Browser, `https://agutroil.github.io/` | Ohne Scrollen den ersten Bildschirm ansehen; danach durch die Seite scrollen; Menü öffnen und schließen | Einstieg, Bild, Kennzahlen und Hinweis auf zwei Neuigkeiten sind ohne Überlappung sichtbar; kein seitliches Scrollen; Menü funktioniert | Abgeschnittene oder überlappende Bereiche, horizontales Scrollen, leere Flächen oder Menüfehler | [ ] |
| D2 | `/projekte/faltora/` | Screenshots ansehen, ein Bild öffnen, nächstes Bild wählen, schließen; bis zum Footer scrollen | Galerie und Dialog passen ins Fenster; Footer ist vollständig; keine Überlappung | Dialog größer als der Bildschirm, Bedienelemente verdeckt, Footer abgeschnitten oder seitliches Scrollen | [ ] |
| D3 | `/suche/` und `/en/search/` | Suchbegriff eingeben, Filter setzen, Ergebnis öffnen; englische Seite ebenso | Suchfeld, Filter und Treffer liegen sauber nebeneinander bzw. untereinander; nichts überlappt; Treffer öffnen sich | Überlappende Filter, unlesbare Treffer, horizontales Scrollen oder Kürzel ohne Wirkung | [ ] |

## 7. Safari auf dem Mac (ohne VoiceOver)

Safari auf macOS mit aktuellem Stand; Bildschirmzoom 100 %, keine Entwicklerwerkzeuge.

| Nr. | Öffnen | Tun | Richtig | Fehler | Abgehakt |
|---|---|---|---|---|---|
| S1 | Safari, `https://agutroil.github.io/` und `/en/` | Beide Startseiten laden, bis zum Footer scrollen, Sprachumschalter und Menü testen | Schrift, Bilder, Farben und Abstände passen; kein seitliches Scrollen; Sprachwechsel und Menü funktionieren | Verschobenes Layout, fehlende Bilder, unlesbare Schrift, Überlauf oder Sprachwechsel defekt | [ ] |
| S2 | `/suche/` und `/en/search/` | Suchbegriff eingeben, warten bis Treffer erscheinen, Filter setzen, Ergebnis mit `Enter` öffnen, `Esc` nutzen | Treffer erscheinen; Filter und Tastenkürzel funktionieren; ohne JavaScript bleibt der Index unten lesbar | Suche bleibt leer/hängt, Filter wirkungslos, Darstellung überlappt oder Index fehlt | [ ] |
| S3 | `/projekte/faltora/` | Screenshot antippen/anklicken, im Dialog vor/nach wechseln, zoomen, schließen; Seite bis Footer scrollen | Galerie öffnet und schließt, Zoom und Bildwechsel funktionieren; Fokus bleibt sichtbar; kein Überlauf | Dialog defekt, Zoom ohne Wirkung, Fokus verloren, Überlappung oder seitliches Scrollen | [ ] |

## Fehler notieren

Zu jedem Fehler notieren: Punkt-Nr., Datum, Gerät/Betriebssystem, Browser,
Vorlesehilfe mit Version, was passiert ist und was erwartet wurde. Screenshot
oder kurze Aufnahme beilegen. Kein Feld als bestanden markieren, wenn ein
Teilschritt nicht funktioniert hat.
