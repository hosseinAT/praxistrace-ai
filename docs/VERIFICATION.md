# Prüfprotokoll

Die folgenden Ergebnisse stammen aus lokalen Testläufen und einem separaten Workflow auf GitHub Actions. Es wurden weder echte Patienteninformationen noch interne Unternehmensquellen verwendet. Alle fachlichen Beispiele und alle Fallzahlen sind synthetisch.

| Prüfung | Beobachtung |
| --- | --- |
| Python 3.12, frische Basisumgebung | Die Installation aus `locks/core.txt` und die vollständige Triage über stdio wurden ausgeführt. |
| Kernsuite | 73 Tests bestanden. Enthält API, FHIR, Transaktionen, Rollen, negative Modellantworten, MCP-Transport und Triage. Die gemessene Zeilenabdeckung dieser Teilmenge beträgt rund 78 %. |
| Optionale Adapter | 8 Tests bestanden. FAISS und ChromaDB führten Suchen aus. LangChain und LlamaIndex liefen gemeinsam in einer Anfrage. Für Azure wurden simulierte Endpunkte und SDK-Objekte verwendet. |
| Lokale Inferenz | 1 weiterer Integrationstest mit echten Gewichten für MiniLM und Qwen bestanden. Hinzu kommt der separate Benchmark über 46 Fragen. |
| Browser | Chromium 151 hat mit einer frischen SQLite-Datei den Weg vom Vorschlag über Rückgabe, zweite Prüfung und Freigabe bis zum Abschluss ausgeführt. Quellenansicht, Feedback, unbekannter Fehler, FHIR, neues Ticket und Auswertung wurden geprüft. Breiten 1344 und 390 Pixel. |
| HTTP-Aufruf ohne Browser | `scripts/demo_client.py` prüfte die HTTP-Anfragen, drei Statuswechsel und die Übereinstimmung der Zitate mit den abgerufenen Belegen. |
| Statische Prüfung | Ruff, Formatprüfung, mypy und der Vergleich des generierten OpenAPI-Schemas mit der eingecheckten Version bestanden. |
| Konfiguration | GitHub-Actions-, GitLab-CI- und Compose-Dateien gegen ihre jeweiligen JSON-Schemata geprüft. Dockerfile geparst, Unix-Shell-Skripte auf Syntax geprüft. |
| Terraform | `terraform init -backend=false` mit AzureRM 4.81.0 und `terraform fmt -check` erfolgreich. Alle fünf TF-Dateien mit einem HCL-Parser eingelesen. |
| Dateipaket | PDF-Metadaten, statische Kontakt- und Geheimnismuster sowie der Inhalt des Auslieferungspakets geprüft. |

## GitHub Actions

Der erste Workflow **Quality** für Commit `3ea1525` lief in allen drei Jobs erfolgreich durch. Die Laufnummer ist 1, die Run-ID ist `51937491077`. Der Code dieses Stands wurde unverändert geprüft.

| Job | Bestätigtes Ergebnis |
| --- | --- |
| `python` | Linting, Typprüfung, 73 Kerntests, Benchmark, Schemaabgleich und Upload des Artefakts `quality-report` bestanden. |
| `image` | Docker Compose prüfte die Konfiguration, baute das Image und startete den Container. Die Anfrage an `/healthz` lieferte den Status `ok`. |
| `iac` | Formatprüfung, Initialisierung mit gesperrter Provider-Version und `terraform validate` bestanden. Die lokale Socket-Beschränkung war auf dem GitHub-Runner kein Hindernis. |

## Offene Prüfungen

- Ein Terraform-Plan gegen eine Zielsubscription, ein Azure-Livebetrieb, die GitLab-Pipeline und die Cloud-Rollenzuweisungen wurden nicht ausgeführt. Die Infrastrukturprüfung auf GitHub bestätigt die formale Gültigkeit. Verfügbarkeit der Modelle, Kontingente und Berechtigungen müssen vor der Bereitstellung separat geprüft werden.
- Die Windows-Starter wurden auf einer Linux-Umgebung erstellt. Die Python-Befehle wurden unter Linux getestet. Eine Ausführung auf einem Windows-PC steht aus.
- Die Tests enthalten Hinweise auf künftige Änderungen an Testbibliotheken. Insbesondere weist der Starlette-Testclient auf den Übergang von httpx zu httpx2 hin. Der getestete Stand ist in den Lockdateien festgehalten.
- Eine manuelle fachliche Validierung mit einer unabhängigen Organisation und ein Test an realen Daten sind nicht erfolgt.

## Reproduktion

```bash
python -m pip install -r locks/dev.txt
sh scripts/verify.sh
python -m pip install ".[azure,frameworks,vectors]"
python -m pytest -m extras -q
python -m pip install playwright
python -m playwright install chromium
python scripts/browser_smoke.py
```

Der Browser-Test verwendet eine temporäre Datenbank und einen eigenständigen API-Prozess. Eine vorhandene Chrome-Installation kann über `BROWSER_BIN` angegeben werden. Für den Modelltest die Anleitung unter [Modelle](MODELS.md) befolgen und dann `python -m pytest -m models -q` mit gesetzten Modellpfaden ausführen. Die Modellvariante kann in einer eigenen Umgebung installiert werden.

Die Prüfsuite ist aufgeteilt. Die 73 Kernfälle, acht Adapterfälle und der Modelltest überschneiden sich nicht. Die 46 Benchmarkfragen werden separat ausgewiesen und nicht zur Testzahl addiert.
