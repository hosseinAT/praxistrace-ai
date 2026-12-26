# Wie gut sind Suche und Antwort?

## Versuchsaufbau

46 deutschsprachige Fragen prüfen einen kleinen synthetischen Bestand. Die Fragen Q01 bis Q24 nennen den Fehlercode direkt. Q25 bis Q36 verwenden Umschreibungen. Q37 bis Q46 prüfen fehlende Belege, Mehrdeutigkeit oder fachfremde Anfragen. Dieser Entwicklungssatz wurde zur Überprüfung und Anpassung der Regeln verwendet. Für Aussagen über andere Daten wäre ein getrennter, bisher ungenutzter Prüfsatz erforderlich.

```bash
python -m praxistrace evaluate --matrix --output artifacts/evaluation.json
```

Der Lauf erstellt je zwölf Suchvarianten aus drei Segmentierungsverfahren und vier Suchkonfigurationen. Die Standardantworten werden separat mit rekursiver Aufteilung, hybrider Suche und erneuter Sortierung gemessen. Die Matrix bewertet nur das Retrieval. Die Laufzeit beginnt nach dem Indexaufbau und enthält bei der Antwortmessung eine erneute Suche. Browser, HTTP und Datenbankprotokollierung zählen nicht dazu.

## Messwerte

| Metrik | Offline-Standard | Mehrsprachiger Encoder und lokales LLM |
| --- | ---: | ---: |
| Gesuchtes Thema an Position 1 | 36 / 36 | 36 / 36 |
| Gesuchtes Thema unter den ersten 3 | 36 / 36 | 36 / 36 |
| Erwarteter Text mit richtiger Themenzuordnung | 35 / 36 | 32 / 36 |
| Fragen ohne Beleg korrekt abgelehnt | 10 / 10 | 10 / 10 |
| Ausgegebene Antworten mit exakten Zitaten | 35 / 35 | 35 / 35 |
| Median der Antwortlatenz | 0,63 ms | 4,99 s |
| 95. Perzentil der Antwortlatenz | 2,07 ms | 6,16 s |

Die beiden Modelläufe sind in [baseline.json](../evaluation/baseline.json) und [local-models.json](../evaluation/local-models.json) dokumentiert. Die Zeitwerte sind einzelne CPU-Messungen und keine Leistungszusicherung. Im lokalen Modellprofil wurden drei Antworten aus korrekten Quellen zusammengestellt, enthielten jedoch den erwarteten Schlüsselbegriff nicht.

**Recall@3** prüft für eine positive Frage, ob einer der drei Treffer den richtigen Fehlercode trägt. Für diese Daten gibt es je Frage genau ein gewünschtes Thema, aber oft mehrere Abschnitte. Die Kennzahl kann deshalb trotz unpassender Satzwahl hoch sein.

**MRR@3** mittelt den Kehrwert des ersten richtigen Rangs. Fehlt der Treffer in den ersten drei, zählt die Frage als null.

**Antworttreffer** verlangt sowohl das erwartete Textfragment als auch die korrekte Zuordnung sämtlicher Belege zum Fehlercode. Synonyme können als Fehler zählen. Eine enthaltene Zeichenfolge beweist keine vollständige inhaltliche Richtigkeit.

**Zitattreue** verlangt die wortgetreue Existenz aller Sätze in ihren jeweiligen Abschnitten. Diese Eigenschaft wird durch den Renderer unterstützt. Daraus lässt sich keine allgemeine Halluzinationsrate ableiten.

## Was ging schief?

- Bei Q32 wird der richtige Abschnitt zum Schattenbetrieb gefunden. Das konservative Wortkriterium lehnt die Frage trotzdem ab. Hilfreich wäre ein Vergleich mit einem separat kalibrierten semantischen Schwellenwert.
- Im lokalen Modelllauf fehlt bei Q05 der erwartete Status `current`, bei Q09 das Feld `If-Match` und bei Q31 die explizite Aussage zu Revisionen. Das Modell wählte Belege aus dem richtigen Abschnitt, ließ aber entscheidende Einzelheiten aus.
- Bei rekursiver Segmentierung erzielt die reine Vektorsuche im Standardprofil 33 von 36 Top-1-Treffern und mit dem Satzencoder 32 von 36. BM25 allein erreicht hier bereits 36. Die Daten belegen keinen generellen Vorteil der komplexeren Variante.

## Qualitätsgrenzen für den Demonstrator

Die Pipeline verlangt mindestens 90 % Recall@3 und 80 % Antworttreffer sowie vollständige Ablehnung der zehn negativen Beispiele und wörtliche Belege in allen ausgegebenen Antworten. Das sind projektinterne Kriterien. Erweiterungen sollten unbekannte Abkürzungen, widersprüchliche Dokumentversionen, eine manuelle Relevanzprüfung und unabhängige Fragen aus mehreren Teams einbeziehen.
