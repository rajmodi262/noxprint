# NOxPrint auf einer Seite

Übersetzung der [englischen Seite](ONE_PAGE.md), gekürzt. Noch nicht von einer Person mit Deutsch als Muttersprache geprüft. Im Zweifel gilt der englische Text.

**Problem.** Ein Katalysator entfernt den größten Teil der Stickoxide (NOx) eines Dieselmotors. Wird er oder der NOx-Sensor langsam schlechter, bemerkt ein fester Grenzwert das oft nicht, weil jeder Motor ein anderes normales Niveau hat.

**Idee.** Jeder Motor wird mit sich selbst verglichen. Die erste Hälfte einer Fahrt zeigt, was üblich ist. Die zweite Hälfte wird jede Minute auf eine dauerhafte Änderung geprüft.

**Was geprüft wurde.** Die Regeln standen vor den Ergebnissen fest. 20 von 29 wurden erfüllt, 9 nicht.

| Test | Ergebnis |
|---|---|
| 61 nie zuvor gesehene Lkw-Motoren, simulierter Verlust von 5 Prozentpunkten | 57 % der Prüfungen in Version 1.3 schlagen an, mit festem Grenzwert 6 %. Ohne Fehler: 1 % |
| 54 Motoren aus Baureihen mit Rückruf wegen verschlissener Katalysatoren | 57 % über der Grenze, gegenüber 2 % von 41 anderen. Das beweist keinen Schaden an einem einzelnen Motor |
| Schiffsdiesel im Prüfstand, 13 echte Fehler | 10 gefunden. Nur 6 richtig benannt: **nicht bestanden** |
| Derselbe Motor, zwei verstopfte Einspritzdüsen | Richtiger Zylinder bei allen 9 Laststufen, kein Alarm bei 26 anderen Teilen |
| Zweiter Schiffsdiesel, 40 kurze Aufnahmen | 39 gefunden, nur 11 richtig benannt: **nicht bestanden** |
| Marineschiff im Dienst, simulierte Änderung | 14 % und 6 % gefunden: **nicht bestanden**. Eine bessere Methode fand danach 97 % in zwei späteren Jahren, mit eigener Regel: bestanden |

Die Motortests ohne NOx-Daten prüfen die Idee, nicht das NOx-Modell.

**Was gebraucht wird.** Ein Windows-PC und ein Messwert pro Sekunde für NOx, CO2 und Abgastemperatur. Kein Internet.

**Was nicht gezeigt wurde.** Kein mtu-Motor wurde geprüft. Jeder Motortyp braucht eine eigene Grenze und einen eigenen Test. Eine Ersparnis wurde nicht gemessen.

**Nächster Schritt.** Ein Versuch neben dem heutigen Ablauf, mit 30 Motoren mit bestätigtem Fehler und 100 ohne.

Raj Modi, Stand 20. Dezember 2026. Studentischer Prototyp, nicht für Sicherheit oder Abgasvorschriften.
