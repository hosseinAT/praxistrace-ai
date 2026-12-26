# Prozess und Architektur

## Welche Arbeit wird automatisiert?

Ein Supportfall beginnt mit einer abgewiesenen Dokumentnachricht. Ohne Hilfsmittel müsste der Support die entscheidende Fehlermeldung suchen, in mehreren Handbüchern nachschlagen, die Zuständigkeit festlegen und den nächsten Schritt an QA übergeben. Ein Sprachmodell darf dabei keine echte Nachricht erneut zustellen.

| Rolle | Zu treffende Entscheidung | Beitrag der Anwendung |
| --- | --- | --- |
| Support | Welcher Prüfschritt passt zum konkreten Fehler? | Vorprüfung ohne Speicherung der Probe, Zuordnung zum Handbuch, belegter Vorschlag |
| Entwicklung | Lässt sich der Fehler reproduzieren? | Strukturierte Fehlerpfade, Testproben und stabile Fehlerkennungen |
| QA | Reicht der Nachweis für eine Freigabe? | Originalabschnitt, Version, Rückgabegrund und Ereignisverlauf |
| Betrieb | Ist der Fall nach Freigabe abschließbar? | Versionsvergleich und erneute Belegprüfung |
| Produkt | Welche Fehler häufen sich? | Aggregation offener Fehlercodes und Rückgaben ohne Freitext |

Ein messbarer nächster Versuch wäre ein Vergleich der Zeit bis zum **fachlich korrekten** Vorschlag mit und ohne Assistenz bei gleich schwierigen Vorgängen. Bisher sind nur technische Laufzeiten und Inhaltsprüfungen gemessen.

## 1. Dokumente und Index

`data/manifest.json` legt freigegebene Pfade, Bereiche und SHA-256-Prüfsummen fest. Ein Blob-Download ist nur eine alternative Datenquelle. Das Manifest bleibt im lokalen Paket. Der Import prüft die Bytes vor dem Parsen, erhält Seitennummern und verwirft den Indexaufbau bei Abweichungen. Die Prüfsumme entdeckt geänderte Bytes. Wer Manifest und Datei ändern kann, könnte beide ersetzen. Das Manifest benötigt deshalb eine unabhängige Freigabe im Entwicklungsprozess.

`scripts/build_manuals.py` erzeugt drei sechsseitige PDFs aus `data/handbook.json` und trägt drei Markdown-Protokolle ein. Bei diesem PDF-Layout werden Kopf- und Fußzeilen entfernt. Unbekannte Seitenlayouts erhalten eine einfache Textauslese. Ein Scan ohne Textebene benötigt eine separate OCR-Lösung. Fremde Dokumente gehören nicht ungeprüft in dieses Labor.

| Strategie | Funktionsweise | Risiko |
| --- | --- | --- |
| fixed | Feste Zeichenfenster pro Abschnitt | Kann Sätze und Wörter trennen |
| recursive | Erst Absätze, dann Sätze, Wörter und zuletzt Zeichen | Thematisch zusammengehörige Absätze können getrennt werden |
| semantic | Ähnlichkeit benachbarter Satzvektoren, Trennung beim unteren Quantil oder Längenlimit | Qualität hängt vom Encoder ab. Im Hash-Profil zählt nur Zeichenähnlichkeit. |

Die ID eines Abschnitts enthält Dokument, Seite, laufende Nummer und einen kurzen Inhaltsfingerabdruck. Geänderte Textstellen verlieren dadurch ihre alte Kennung. Im Standardprofil ergeben sich 48 Abschnitte aus 24 Themen.

## 2. Suche und Auswahl

1. Die Anfrage wird normalisiert. Auffällige Eingaben werden verworfen. Ein erkannter Fehlercode schränkt den Suchraum ein. Zwei Codes gleichzeitig lösen eine Rückfrage aus.
2. BM25 gewichtet seltene Wörter und berücksichtigt die Textlänge. Der zweite Suchpfad vergleicht normalisierte Vektoren. Die Standardvariante nutzt Zeichen-Trigramme. Die Modellvariante arbeitet mit gelernten Satzvektoren.
3. Die Ranglisten werden mit Reciprocal Rank Fusion zusammengeführt. Pro Suchpfad zählt `1 / (30 + Rang)`. Das vermeidet einen direkten Vergleich der unterschiedlich skalierten Rohwerte.
4. Eine nachvollziehbare Heuristik gewichtet Abdeckung im Text, Überschrift und Code. Sie ist kein trainierter Cross-Encoder. Das Verfahren ist auf kleine Bestände ausgelegt. Der Beispielindex bewertet für jede Abfrage den gesamten Bestand und wendet die Bereichsfilter bei der Kandidatenauswahl an. Diese Filter ersetzen keine Zugriffskontrolle.
5. Vor der Antwort ist eine lexikalische Mindestübereinstimmung erforderlich. Eine hohe Vektorähnlichkeit allein reicht nicht aus. Die Satzauswahl berücksichtigt ausschließlich Treffer zum besten Fehlerabschnitt.
6. Im Standardmodus werden bis zu drei Sätze des besten Abschnitts ausgegeben. Im Modellmodus liefert das Modell Satznummern. Der Renderer löst sie gegen den Index auf. Ungültige IDs, zusätzliche Felder und doppelte Nummern führen zum Abbruch.

Ein korrektes Zitat kann inhaltlich unpassend sein. Eine Fundstelle prüft die Herkunft eines Satzes, seine fachliche Relevanz muss separat bewertet werden.

## 3. Workflow und Konsistenz

```mermaid
stateDiagram-v2
    [*] --> open
    open --> review : Vorschlag
    review --> returned : QA gibt zurück
    returned --> review : Überarbeitung
    review --> approved : QA gibt frei
    approved --> closed : Betrieb schließt ab
    closed --> [*]
```

Eine eindeutige Ereigniskennung verhindert doppelte Vorgänge bei wiederholter Zustellung. Derselbe Schlüssel mit geändertem Fehlercode ergibt HTTP 409. Eine Freigabe verlangt die erwartete Ticketversion. SQLite sperrt die kurze Schreibtransaktion mit `BEGIN IMMEDIATE`. Die Anwendung prüft Zustand und Version erneut, aktualisiert den Datensatz und schreibt das Verlaufsereignis atomar.

Die Modellanfrage findet vor der Transaktion statt. Zwei konkurrierende Entwürfe können daher beide Rechenzeit verbrauchen, aber nur einer darf dieselbe Ticketversion ändern. In der Statistik können beide Anfragen auftauchen.

## 4. Schnittstellen und Grenzen

Die Weboberfläche und die REST-Aufrufe nutzen dieselbe Dienstschicht. Der lokale MCP-Server bietet nur Leseoperationen und keine frei formulierten SQL-Abfragen an. Der MCP-Client prüft die zurückgelieferten Abschnitte erneut gegen den lokalen Index. Auswahl und Reihenfolge der Werkzeuge sind bewusst im Programm festgelegt.

Für größere Installationen wären ein versionierter zentraler Index, asynchrone Importe, abrufseitige Zugriffsrechte, ein transaktionaler Datenbankdienst und eine isolierte Dokumentverarbeitung erforderlich. Das aktuelle System ist ein einzelner Prozess pro Datenbestand.
