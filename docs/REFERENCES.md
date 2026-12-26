# Technische Referenzen

Die Handbücher und Protokolle enthalten eigenständig formulierte Testtexte. Fehlerkennungen, Rollen, Größenobergrenzen, Wiederholungsintervalle, Abläufe und Beispieldaten gehören zum erfundenen Testsystem. Die folgenden Originaldokumentationen dienen der fachlichen Einordnung.

| Bereich | Referenz | Verwendung |
| --- | --- | --- |
| FHIR R4 | [DocumentReference](https://hl7.org/fhir/R4/documentreference.html) | Struktur von content und attachment |
| FHIR R4 | [Attachment](https://hl7.org/fhir/R4/datatypes.html#Attachment) | Zusammenhang von data und contentType |
| FHIR R4 | [OperationOutcome](https://hl7.org/fhir/R4/operationoutcome.html) | Strukturierte Fehler und Feldpfade |
| FHIR R4 | [HTTP](https://hl7.org/fhir/R4/http.html) | Versionsbezogene Änderungen |
| MCP | [Werkzeuge](https://modelcontextprotocol.io/specification/2025-11-25/server/tools) | Getrennte, lesende Werkzeuge |
| Azure | [OpenAI-Endpunkte](https://learn.microsoft.com/azure/developer/ai/how-to/switching-endpoints) | Modell- und Deploymentnamen |
| Azure | [Embeddings](https://learn.microsoft.com/azure/ai-services/openai/how-to/embeddings) | Tokenziel und Vektoranfragen |
| Azure | [Imageabruf per Managed Identity](https://learn.microsoft.com/azure/container-apps/managed-identity-image-pull) | Zugriff auf die Container Registry |
| Azure | [Speicher in Container Apps](https://learn.microsoft.com/azure/container-apps/storage-mounts) | Grenzen des temporären Speichers |
| GitLab | [OIDC mit Azure](https://docs.gitlab.com/ci/cloud_services/azure/) | Kurzlebige CI-Identität |
| Terraform | [AzureRM](https://registry.terraform.io/providers/hashicorp/azurerm/latest/docs) | Cloud-Ressourcen |
| Lokaler Encoder | [Mehrsprachiges MiniLM](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2) | Optionale Gewichtedateien |
| Lokales Sprachmodell | [Qwen2.5-0.5B-Instruct](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct) | Eingeschränkte Satzauswahl |

Die vorgegebenen Beschränkungen auf genau einen eingebetteten Anhang und ausschließlich PDF sind lokale Testentscheidungen. Die Prüfung deckt nur eine Teilmenge des Standards ab.
