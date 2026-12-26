# Azure-Labor und GitLab CI/CD

Dieses Profil ist optional und kann laufende Kosten verursachen. Die lokale Demo benötigt kein Cloud-Konto. GitHub Actions hat den Terraform-Provider initialisiert und die Konfiguration erfolgreich validiert. Eine Bereitstellung in Azure wurde nicht durchgeführt. Nur in einer isolierten Testumgebung mit synthetischen Daten verwenden.

## Ressourcen und Zugriff

| Ressource | Aufgabe | Berechtigung der Laufzeitidentität |
| --- | --- | --- |
| Container Apps | Interne API mit einer Replik | Benutzerseitig zugewiesene Managed Identity |
| Container Registry | Container-Image der getesteten Revision | AcrPull |
| Azure OpenAI | Deployments `chat` und `embedding` | Cognitive Services OpenAI User |
| Blob Storage | Sechs zugelassene Quelldateien im Container `knowledge` | Storage Blob Data Reader auf dem Container |
| Key Vault | Dienstschlüssel für die vier API-Rollen | Key Vault Secrets User auf dem dedizierten Labortresor |

Die Anwendung verwendet eine Managed Identity für die Azure-Dienste. Sie speichert keine Azure-Zugangsschlüssel in Dateien. Die API selbst akzeptiert im geschützten Modus vier getrennte Rollen-Tokens. Diese Rollen sind nicht mit der Azure-Dienstidentität gleichzusetzen. Der öffentliche Demo-Modus, die Rollenumschaltung in der Oberfläche und MCP über stdio sind im Cloud-Profil deaktiviert.

**Wichtig für den Betrieb.** Der Ingress der Anwendung ist intern. Für Vault, Storage und Modellendpunkt sind keine Private Endpoints eingerichtet. Netzwerkisolation, Kostenalarme, ein externer geschützter Terraform-State und eine langlebige Workflow-Datenbank sind vor einer weitergehenden Nutzung separat zu planen. SQLite liegt im Cloud-Container auf temporärem Speicher. Ein Neustart oder Revisionswechsel kann alle Ticketdaten entfernen.

## Stufe 1 · Terraform vorbereiten

Eine fachlich und finanziell freigegebene Laborsubscription, Terraform ab 1.10, Azure CLI und Zugriff auf die benötigten Modellkontingente werden vorausgesetzt. Das Konto für die Bereitstellung benötigt Berechtigungen zum Anlegen der Ressourcen und Rollenzuweisungen. Für das Einspielen von Quellen und Schlüsseln werden getrennte Datenzugriffsrechte benötigt.

```bash
cd infra/azure
terraform init -backend=false -lockfile=readonly
terraform fmt -check
terraform validate
cp lab.tfvars.example lab.tfvars
```

Einen eindeutigen Präfix, die freigegebene Region, verfügbare Modellnamen, konkrete Versionen, SKU und Kapazität eintragen. Das Chatmodell muss den v1-Chat-Endpunkt mit JSON-Ausgabe, `temperature=0` und `max_completion_tokens` unterstützen. Der Rollen- und Modellzugriff muss vor der Demonstration in der gewählten Region geprüft werden.

Im ersten Durchlauf bleibt `image_tag` leer. So werden die Basisressourcen ohne eine noch nicht vorhandene Anwendungsrevision geplant. Bei einem bereits laufenden System darf der Wert nicht wieder geleert werden. Terraform würde sonst die Container App zum Entfernen vormerken.

```bash
export ARM_SUBSCRIPTION_ID="$(az account show --query id -o tsv)"
terraform plan -var-file=lab.tfvars -out=bootstrap.tfplan
# Erst nach Prüfung von Kosten, Zielen, Zugriffsrechten und Plan anwenden
terraform apply bootstrap.tfplan
terraform output
cd ../..
```

Lokalen Terraform-State geschützt halten. Er gehört niemals ins Repository oder in Build-Artefakte. Das Modul enthält keine Secrets als Terraform-Variablen.

## Stufe 2 · Wissensbasis und Schlüssel

Nur die attestierten Dateien in den privaten Blob-Container übertragen. Die Pfade müssen dem Manifest entsprechen.

```bash
storage=$(terraform -chdir=infra/azure output -raw knowledge_account)
az storage blob upload-batch --account-name "$storage" --auth-mode login --destination knowledge --source data/manuals --destination-path manuals --pattern "*.pdf"
az storage blob upload-batch --account-name "$storage" --auth-mode login --destination knowledge --source data/protocols --destination-path protocols --pattern "*.md"
```

Im dedizierten Tresor ein Secret `role-keys` als JSON-Objekt mit genau den Feldern `support`, `qa`, `ops` und `product` anlegen. Jeweils unabhängige zufällige ASCII-Werte ohne Leerzeichen und mit mindestens 32 Zeichen verwenden. Keine Werte in Befehlszeilen, Chat, Terraform oder CI-Ausgaben einfügen. Die Runtime benötigt ausschließlich Leserechte. Den Zugriff der bereitstellenden Identität nach der Einrichtung prüfen.

## Stufe 3 · Erstes Image und Revision

```bash
export ACR_NAME="$(terraform -chdir=infra/azure output -raw registry | cut -d. -f1)"
export CI_COMMIT_SHA="$(git rev-parse HEAD)"
sh scripts/cloud-build.sh
terraform -chdir=infra/azure plan -var-file=lab.tfvars -var="image_tag=$CI_COMMIT_SHA" -out=app.tfplan
terraform -chdir=infra/azure apply app.tfplan
```

Diesen Image-Tag für alle nachfolgenden Terraform-Pläne übernehmen. Der interne Endpunkt wird aus einer berechtigten Arbeitslast innerhalb der Container-Apps-Umgebung geprüft. `/healthz` muss 200 liefern. `/v1/info` muss ohne Rollen-Token 401 liefern. Mit einem gültigen Dienstzugang zusätzlich einen Testfall inklusive Quellenreferenz prüfen. Berechtigungen können zeitversetzt wirksam werden.

## GitLab-Pipeline und Rücksetzung

Die GitLab-Pipeline prüft Stil, Typen, Tests, Prompt-Vertrag, Benchmark, Adapter und Terraform. Die Azure-Jobs laufen erst, wenn die Basisressourcen existieren, das Projekt eine passende föderierte Identität hat und der geschützte Standardbranch verwendet wird. Die OIDC-Vertrauensbeziehung auf Projekt und Branch beschränken. Die Audience lautet `api://AzureADTokenExchange`.

Geschützte Variablen für `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID`, `ACR_NAME`, `AZURE_GROUP` und `AZURE_APP` konfigurieren. Der Dienst benötigt die beschränkten Rechte für den ACR-Build sowie das Aktualisieren und Prüfen der bestehenden Container App. `ENABLE_AZURE_LAB=true` aktiviert die automatisierte Auslieferung für diesen Branch. Der Azure-CLI-Runner muss die Container-Apps-Befehle unterstützen.

Der Build überträgt einen begrenzten Kontext. Die Auslieferung wartet darauf, dass die neueste bereite Revision das erwartete Image referenziert. Bei einem Fehler den vorherigen geprüften Tag verwenden. Den aktuellen Tag stets auch im nächsten Terraform-Plan übernehmen, um ungewollte Rücksetzungen zu vermeiden. Die Rücksetzung eines Images stellt keine vorherigen Datenbankinhalte wieder her.

Nach dem Versuch laufende Kosten und Aufbewahrung prüfen. Beim Abbau Schutzfristen des Tresors und abhängige Ressourcen beachten. GitHub Actions enthält ausschließlich Prüfungen und veröffentlicht keine Cloud-Ressourcen.
