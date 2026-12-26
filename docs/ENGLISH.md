# PraxisTrace AI · Technical overview

PraxisTrace is a local engineering demonstrator for the support team of a fictitious document gateway. It turns a failed import into a reviewable proposal with page-level evidence. A reviewer can return or approve the proposal. Only the operations role can close the ticket. All example documents, messages and workflow events are synthetic.

## Quick start

From the repository root, use Python 3.12 in a virtual environment.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r locks/core.txt
python -m praxistrace serve
```

Open [the local app](http://127.0.0.1:8040). On Windows run `Start-Demo.cmd` instead. The interface and example corpus are in German. Run `python scripts/demo_client.py` in a second terminal to exercise the API end to end.

## How to review this repository

1. Inspect [the preflight](../praxistrace/fhir.py) for a limited FHIR R4 DocumentReference profile. A missing PDF media type produces a structured OperationOutcome. An embedded URL is never followed.
2. Follow [the retrieval code](../praxistrace/rag/retrieve.py) from a filtered candidate set through rank fusion to the evidence gate. The default uses character trigrams and BM25. Optional encoders support local and Azure inference.
3. Review [the output contract](../praxistrace/rag/generate.py). The model selects source sentences and the renderer attaches the actual quotes. The local decoder restricts valid choices. Extractive mode needs no model weights.
4. Trace [the workflow transaction](../praxistrace/store.py). The version check, state update and audit entry are atomic. Concurrent proposals can perform duplicate computation, but cannot both update the same version.
5. Run `python -m praxistrace triage 1` to invoke the MCP server over stdio. The client calls four read-only tools and verifies the returned evidence against a local manifest.
6. Run `python -m praxistrace evaluate --matrix`. The 46 synthetic questions are a development set. The exact-quote check measures source fidelity separately from the answer key.

The local baseline matched 35 of 36 positive answer keys. The small local model profile matched 32. Both declined 10 unsupported questions. Direct code matches make this benchmark relatively easy. See [measurements and limitations](EVALUATION.md).

The optional Azure deployment uses a managed identity, a private document container, Key Vault and internal Container Apps ingress. Azure service calls were tested with mocks. No live cloud environment was deployed. The local role selector is a teaching feature. Do not expose it to other users or supply personal or clinical data.
