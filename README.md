# PraxisTrace AI

**Vom fehlgeschlagenen Dokumentenimport zum geprüften Lösungsvorschlag.**

PraxisTrace hilft einem technischen Supportteam, Fehler bei der Übernahme von PDF-Dokumenten einzugrenzen. Die Anwendung prüft eine synthetische FHIR-Nachricht, findet passende Stellen in Handbüchern und legt den Vorschlag der Qualitätssicherung vor. Der Betrieb schließt den Vorgang nach Freigabe ab.

*Local-first engineering demonstrator for document ingestion, evidence retrieval and human review. Includes an English [quick start](docs/ENGLISH.md), an [OpenAPI contract](docs/openapi.json) and a reproducible [evaluation](docs/EVALUATION.md).*

## In drei Minuten starten

**Windows** mit Python 3.12. Den Projektordner vollständig entpacken und `Start-Demo.cmd` ausführen. Für Linux oder macOS mit Python 3.12 genügt `sh scripts/start.sh`. Beim ersten Start werden die Python-Pakete installiert. Anschließend [127.0.0.1:8040](http://127.0.0.1:8040) öffnen.

Alternativ aus dem Projektverzeichnis mit Python 3.12 und eigener virtueller Umgebung arbeiten.

```bash
python -m venv .venv
# Linux / macOS
source .venv/bin/activate
# In PowerShell stattdessen .\.venv\Scripts\Activate.ps1
python -m pip install -r locks/core.txt
python -m praxistrace serve
```

Docker Compose wurde in GitHub Actions mit einem HTTP-Gesundheitstest geprüft. `docker compose up --build` veröffentlicht die Demo auf der lokalen Loopback-Adresse. `docker compose down` stoppt sie und erhält das Datenvolume.

Die Standardkonfiguration läuft nach der Installation offline. Sie arbeitet mit Zeichen-Trigrammen und extraktiven Antworten. Die [lokale Modellvariante](docs/MODELS.md) kombiniert einen mehrsprachigen Sentence-Transformer mit einem kleinen Sprachmodell. Azure wird nur in einem gesonderten [Labormodus](docs/AZURE.md) aktiviert.

## Den ersten Fehler nachstellen

1. **FHIR-Prüfung** öffnen. „Falscher Medientyp“ auswählen und die Vorprüfung starten. Im OperationOutcome steht der Fehlerpfad `DocumentReference.content[0].attachment.contentType`.
2. **Vorgang anlegen** wählen. Das Ticket enthält nur den Fehlercode und festgelegte technische Angaben. Die Probe wird verworfen.
3. **Vorschlag zur Prüfung erstellen** anklicken. Den Quellenlink öffnen und Seite 1 des [Handbuchs zum Dokumenteneingang](data/manuals/DOC.pdf) vergleichen. Der Beleg nennt `application/pdf` und einen getrennten Header-Test.
4. Zur **Demorolle QA** wechseln, eine Rückgabe mit Grund testen, den Vorschlag erneut einreichen und freigeben. Erst die Rolle **Betrieb** darf den Vorgang schließen.
5. In der **Wissenssuche** nach `IMP-999` fragen. Die Anwendung hat keinen passenden Nachweis und verweigert einen Vorschlag. Die **Auswertung** zeigt Fallzahlen, Rückgaben und Feedback.

Die Rollenumschaltung ist eine Lernfunktion. Ausschließlich synthetische Beispiele verwenden. Der Demonstrator stellt keine Diagnose, hat keine Verbindung zu einer Praxis und versendet keine Nachrichten.

## Zwei zusammenhängende Komponenten

| Komponente | Implementierung | Nachweis |
| --- | --- | --- |
| Dokumentenassistent | PDF- und Markdown-Import, Seitenbezug, drei Chunking-Verfahren, BM25 und Vektorsuche, erneute Sortierung und belegte Antworten | [RAG-Code](praxistrace/rag), [46 Testfragen](evaluation/questions.jsonl) |
| Assistenzplattform | FastAPI, SQLite, Versionsprüfung, Freigaben, Feedback, FHIR-Vorprüfung und vier lesende MCP-Werkzeuge | [API](praxistrace/api.py), [Workflow](praxistrace/store.py), [MCP-Client](praxistrace/agent.py) |
| Optionale Modellpfade | Sentence-Transformers, lokales LLM, Azure OpenAI, FAISS, ChromaDB, LangChain und LlamaIndex | [Modellbetrieb](docs/MODELS.md), [Adaptertests](tests/test_rag.py) |
| Auslieferung | Docker, GitHub Actions, GitLab CI/CD, Terraform, Azure Container Apps, Blob Storage und Key Vault | [Prüfstatus](docs/VERIFICATION.md), [Azure-Labor](docs/AZURE.md) |

```mermaid
flowchart TD
    A["Synthetische FHIR-Probe"] --> B["Vorprüfung"]
    B --> C["Fehlercode und Ticket"]
    D["PDF und Protokolle"] --> E["Index mit Seitenbezug"]
    C --> F["Hybride Suche"]
    E --> F
    F --> G{"Beleg ausreichend?"}
    G -->|Nein| H["Rückfrage"]
    G -->|Ja| I["Vorschlag mit Zitaten"]
    I --> J{"QA-Prüfung"}
    J -->|Rückgabe| C
    J -->|Freigabe| K["Abschluss durch Betrieb"]
```

## Prüfstatus

Der Workflow **Quality** prüft Python, den Docker-Start einschließlich HTTP-Aufruf und die Terraform-Konfiguration. Der erste Lauf war in allen drei Jobs erfolgreich. Zusätzlich wurden die optionalen Adapter, das lokale Sprachmodell und der Browserablauf separat getestet. Das [Prüfprotokoll](docs/VERIFICATION.md) unterscheidet ausgeführte Tests und ausstehende Cloud-Prüfungen.

## Reproduzierbare Ergebnisse

| Messung auf dem synthetischen Entwicklungssatz | Standard | Lokale Modelle |
| --- | ---: | ---: |
| Gesuchter Fehlerabschnitt unter den ersten drei Treffern | 36 / 36 | 36 / 36 |
| Antwort mit erwarteter Textstelle und passendem Abschnitt | 35 / 36 | 32 / 36 |
| Unbelegte Fragen abgelehnt | 10 / 10 | 10 / 10 |
| Antwortzeit p95 auf der Test-CPU, ohne Indexaufbau | 2,1 ms | 6,16 s |

Die beiden Varianten ändern gleichzeitig den Encoder und die Satzauswahl. Der Vergleich isoliert keinen einzelnen Modelleffekt. 24 der positiven Fragen enthalten den Fehlercode. Das erleichtert die Suche erheblich. Die Referenzmessungen enthalten [jeden Standardfall](evaluation/baseline.json) und [jeden Modellfall](evaluation/local-models.json) einschließlich der Fehlschläge.

```bash
python -m praxistrace ask "Was tun bei IMP-415?"
python -m praxistrace triage 1
python -m praxistrace evaluate --matrix
python -m pip install -r locks/dev.txt
python -m pytest -m "not extras and not models" -q
```

## Weiterführende Dokumentation

- [Technischer Entwurf und Prozessanalyse](docs/ARCHITECTURE.md)
- [API, MCP und konkrete Beispielaufrufe](docs/API.md)
- [Modelle und lokale Reproduktion](docs/MODELS.md)
- [Messmethode, Grenzen und Fehlersuche](docs/EVALUATION.md)
- [Datenschutz, Rollen und Risikogrenzen](docs/PRIVACY.md)
- [Cloud-Betrieb und CI/CD](docs/AZURE.md)
- [Prüfprotokoll und offene Arbeiten](docs/VERIFICATION.md)
- [Verwendete Standards und Dokumentationen](docs/REFERENCES.md)

**Projektstatus.** Lokal getesteter Prototyp mit synthetischen Daten. Das Projekt ist kein vollständiger FHIR-Validator. Für produktive Nutzung fehlen unter anderem eine fachliche Validierung, individuelle Identitäten, persistenter Cloud-Speicher für den Workflow und die Freigabe der Betriebsumgebung.
