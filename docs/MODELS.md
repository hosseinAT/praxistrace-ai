# Modellvarianten und Reproduktion

Alle Befehle setzen das Projektverzeichnis und eine aktive Python-3.12-Umgebung voraus. Änderungen an Umgebungsvariablen erfordern einen Neustart des Servers. Die Beispielzeilen mit `export` gelten für eine POSIX-Shell. In PowerShell wird beispielsweise `$env:PT_BACKEND = "faiss"` verwendet.

## Ohne Modellgewichte

```bash
python -m pip install -r locks/core.txt
python -m praxistrace ask "Was tun bei OPS-503?"
```

Die Standardvariante vereint BM25 mit 2048-dimensionalen Zeichen-Trigramm-Vektoren. Die Antwort entsteht aus Sätzen des am höchsten bewerteten Abschnitts. Dieser Modus ist schnell und gut nachvollziehbar. Er demonstriert keine Inferenz eines neuronalen Netzes.

## Lokales Inferenzprofil

Die Referenzmessung verwendete Python 3.12, eine CPU, PyTorch 2.8.0+cpu, Transformers 4.57.6 und Sentence-Transformers 5.7.0. Der Download ist optional und benötigt für die Gewichte zusammen ungefähr 1,46 GB, dazu Platz für Bibliotheken und Arbeitsspeicher. Vor dem Download Modellbedingungen und Nutzungsrechte prüfen.

```bash
python -m pip install -r locks/core.txt
# CPU-Beispiel unter Linux
python -m pip install torch==2.8.0 --index-url https://download.pytorch.org/whl/cpu
python -m pip install sentence-transformers==5.7.0 transformers==4.57.6
python scripts/fetch_models.py
python scripts/fetch_models.py --verify-only
export PT_ENCODER=sentence PT_GENERATOR=local
export PT_SENTENCE_DIR=models/minilm PT_LLM_DIR=models/qwen
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1
python -m praxistrace ask "Welcher Medientyp ist bei IMP-415 richtig?"
python -m praxistrace evaluate --matrix --output artifacts/local-models.json
```

Der Download-Helfer referenziert feste Revisionen und prüft die SHA-256-Werte beider Gewichtsdateien. Er fordert keine externen Python-Module aus Modell-Repositories an. Zur Laufzeit werden die Modellpfade ausschließlich lokal aufgelöst. Modellgewichte sind nicht Teil des Quellpakets.

Der mehrsprachige MiniLM-Encoder bildet Text auf normalisierte 384-dimensionale Vektoren ab. Das lokale Modell Qwen2.5-0.5B-Instruct verarbeitet eine Frage und maximal sechs Kandidatensätze. Ein eingeschränkter Decoder hält den ersten, lexikalisch priorisierten Satz fest und wählt bis zu zwei zusätzliche Belege aus zulässigen JSON-Fortsetzungen. Die Entscheidung über fehlende Evidenz liegt bei der vorgeschalteten Prüfung. Das Modell schreibt keine freie Fachantwort.

## Optionale Adapter

```bash
python -m pip install -r locks/dev.txt
python -m pip install ".[vectors,frameworks,azure]"
python -m pytest -m extras -q
PT_BACKEND=faiss python -m praxistrace ask "Was tun bei IMP-415?"
PT_BACKEND=chroma python -m praxistrace ask "Was tun bei OPS-429?"
PT_PIPELINE=frameworks python -m praxistrace ask "Was tun bei QA-101?"
PT_CHUNKING=semantic python -m praxistrace evaluate
```

| Option | Zulässige Werte | Wirkung |
| --- | --- | --- |
| `PT_ENCODER` | `hash`, `sentence`, `azure` | Gemeinsames Vektormodell für Dokumente und Fragen |
| `PT_GENERATOR` | `extractive`, `local`, `azure` | Satzauswahl und Belegkontrolle |
| `PT_CHUNKING` | `fixed`, `recursive`, `semantic` | Segmentierung bei Indexaufbau |
| `PT_BACKEND` | `numpy`, `faiss`, `chroma` | Exakte Suche, FAISS IndexFlatIP oder Chroma im Arbeitsspeicher |
| `PT_PIPELINE` | `native`, `frameworks` | Direkter Aufruf oder LangChain-Runnables mit LlamaIndex-Retriever |
| `PT_DB` | lokaler Pfad | Getrennter Zustand für einen Testlauf |
| `PT_DATA` | lokales Verzeichnis | Dokumentenmanifest und freigegebene Quellen |

Die optionalen Frameworks verwenden dieselben Belegregeln. FAISS und Chroma erhalten bereits berechnete Vektoren. Chroma lädt kein Standardmodell. Ein Wechsel der Segmentierung kann bestehende Beleg-IDs verändern. Für Vergleichsläufe jeweils eine separate Testdatenbank verwenden.

## Quellenbestand ändern

Die Handbuchtexte liegen in `data/handbook.json`. Das Skript `python scripts/build_manuals.py` erzeugt PDFs und das Manifest neu. In derselben Umgebung wiederholen, dann den Unterschied prüfen und Tests starten. Ein neuer Themenbereich benötigt zusätzliche Prüffragen. Nie reale personenbezogene Inhalte einchecken. Lokale Modellordner und Laufzeitdaten sind von Git ausgeschlossen.
