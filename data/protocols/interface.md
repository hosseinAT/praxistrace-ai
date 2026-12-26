# DEV-301 · Formatfehler

Bei DEV-301 die JSON-Struktur gegen den erwarteten Ressourcen-Typ DocumentReference prüfen. Die Verarbeitung anderer Ressourcentypen im PDF-Testpfad ablehnen. Die Entwicklung reduziert den Fall auf das kleinste reproduzierbare Muster.

Fehlt die Struktur content, muss die Prüfung einen stabilen Fehlerpfad liefern. Die Rückgabe darf keine eingegebenen Bytes wiederholen. Die Tests protokollieren nur die Fehlerklasse.

# DEV-302 · Veralteter Index

Bei DEV-302 den Prüfsummenvergleich zwischen Dokumentenmanifest und lokaler Datei wiederholen. Nach einer freigegebenen Änderung die Wissensbasis neu aufbauen. Einen inkonsistenten Bestand nicht für Antworten verwenden.

Die Quellenkennung kombiniert Dokument, Seite und Abschnitt mit einem Auszug der Inhaltsprüfsumme. Alte Vorschläge dürfen nach einem Quellenwechsel nicht ungeprüft freigegeben werden. Vor der Freigabe die Belege erneut auflösen.
