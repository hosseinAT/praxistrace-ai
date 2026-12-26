# API und Model Context Protocol

Die Datei [openapi.json](openapi.json) beschreibt das Datenmodell. Die lokale Demo liefert sie unter `GET /openapi.json`. Der geschützte Modus deaktiviert die Weboberfläche und das öffentliche Schema. Die folgende Sequenz läuft mit einer frischen Demo im Projektverzeichnis.

```bash
python -m praxistrace serve
```

In einem zweiten Terminal mit derselben Python-Umgebung den vollständigen Ablauf starten.

```bash
python scripts/demo_client.py
```

| Aufruf | Bedeutung |
| --- | --- |
| `GET /healthz` | Start abgeschlossen |
| `GET /v1/info` | Aktives Profil, Abschnittszahl, Fehlerkatalog |
| `POST /v1/inspect` | Prüft eine synthetische DocumentReference und liefert ein OperationOutcome |
| `POST /v1/search` | Gibt Treffer mit BM25-, Vektor- und Rangwerten zurück |
| `POST /v1/ask` | Liefert Status, Antwort, Satzbelege, Laufzeit und Anfrage-ID |
| `GET /v1/sources/{source_id}` | Löst eine Belegkennung zum Originalabschnitt auf |
| `POST /v1/feedback/{request_id}` | Speichert genau eine aktualisierbare Bewertung je Anfrage |
| `POST /v1/tickets` | Legt einen Vorgang mit stabiler Ereigniskennung an |
| `GET /v1/tickets?state=review` | Zeigt die Warteschlange einer Phase |
| `GET /v1/tickets/{tid}` | Liefert den letzten Stand |
| `POST /v1/tickets/{tid}/transition` | Führt einen versionsgebundenen Zustandswechsel aus |
| `GET /v1/tickets/{tid}/events` | Zeigt Rollen, Schritte, Gründe und Beleg-IDs |
| `GET /v1/summary` | Aggregiert offene Fälle, Status und Rückmeldungen |

```json
{"text":"Welcher Medientyp ist bei IMP-415 richtig?","area":"import","document":"DOC","k":3}
```

Ein gültiger Aufruf ohne Beleg liefert HTTP 200 mit `status=insufficient`. Fehlerhafte Eingaben geben HTTP 422 zurück. Geschützte Endpunkte verwenden HTTP 401 bei fehlender Anmeldung und HTTP 403 bei unzulässigen Rollen. Nach einem Versionskonflikt den aktuellen Zustand erneut laden. Jede POST-Anfrage erfordert JSON mit bekannter Länge bis 32 KiB.

## MCP prüfen

```bash
python -m praxistrace triage 1
python -m pytest tests/test_mcp.py tests/test_agent.py -q
```

Die Triage startet einen eigenen stdio-Prozess und führt einen echten MCP-Handshake durch. Der Prozess bietet vier Werkzeuge an.

| Werkzeug | Eingabe | Ausgabe |
| --- | --- | --- |
| `get_ticket` | `ticket_id` | Technische Ticketdaten |
| `ticket_timeline` | `ticket_id` | Prüfverlauf |
| `queue_metrics` | keine | Feste SQL-Aggregate, darunter die acht häufigsten offenen Fehler |
| `search_documents` | `question`, `limit` | Textauszüge und Rangwerte |

Außerdem gibt es eine Ressourcen-Vorlage `praxis://knowledge/{source_id}` und den Prompt `triage`. Bei einem MCP-Host den absoluten Pfad zum Python-Interpreter und das Projektverzeichnis als Arbeitsordner konfigurieren. Die folgenden Werte sind Platzhalter.

```json
{
  "mcpServers": {
    "praxistrace": {
      "command": "/APP/.venv/bin/python",
      "args": ["-m", "praxistrace", "mcp"],
      "cwd": "/APP",
      "env": {"PT_MODE":"demo", "PT_ALLOW_CLOUD":"false"}
    }
  }
}
```

Der Zugriff setzt eine vertrauenswürdige lokale Umgebung voraus. Es wird kein MCP-Port geöffnet. Ein Host mit externer Modellanbindung kann abgerufene Inhalte weitergeben. Ausschließlich freigegebene Testdaten verwenden.
