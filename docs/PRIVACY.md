# Datenfluss und Verantwortungsgrenzen

Dieses Projekt ist ein Labor für technische Abläufe. Ausschließlich synthetische Daten sind vorgesehen. Die vorliegenden Maßnahmen sind kein Nachweis einer rechtlichen oder klinischen Freigabe.

## Was verarbeitet die Anwendung?

| Eingang | Verwendung | Dauerhafte Ablage in der Demo |
| --- | --- | --- |
| Frage | Normalisierung, Suche, optionale Modellauswahl | Ergebnisstatus, Rolle, Dauer, Modus, Anfrage-ID und Quellenkennungen |
| FHIR-Probe | Ausgewählte Struktur-, Header- und Medientypprüfungen im Speicher | Keine Speicherung der Probe |
| Ticket | Fehlercode und synthetische Ereigniskennung | Status, Ereignisse, Zuständigkeit, Fehlercode und ausgewählte Handbuchzitate |
| Feedback | Festgelegte Bewertung je Anfrage | Kategorie und Anfrage-ID |
| PDF und Markdown | Index beim Start | Dateien im Testpaket, optional in einem privaten Blob-Container |

Der Befehl `python -m praxistrace purge --days 14` löscht lokal Anfragespuren, die älter als 14 Tage sind, einschließlich zugehöriger Rückmeldungen. Ohne Aufruf findet keine Bereinigung statt. Ticketdaten, Quelltexte und Ereignisverläufe bleiben separat erhalten. SQLite-Sicherungen und Serverprotokolle müssen außerhalb der Anwendung berücksichtigt werden.

## Risikokontrollen

- Die Anwendung gibt bei Validierungsfehlern keine Eingabe zurück. Der eingebaute Server deaktiviert HTTP-Zugriffsprotokolle. Andere Systeme wie Proxy, Plattformprotokolle oder externe Modellanbieter sind davon unabhängig.
- Einfache Muster erkennen einige Kontaktangaben, Zugangsdaten, klinische Fragen und Manipulationsversuche. Diese Filter erkennen nicht alle Namen oder sensiblen Inhalte und ersetzen keine Anonymisierung.
- Die FHIR-Prüfung lädt keine angegebenen URLs. Interne Fehlermeldungen bestehen aus vordefinierten Texten. Eine synthetische Base64-Probe dient der Prüfung eines Headers. Vollständige Dokumente, Virenprüfung, OCR und FHIR-Profilvalidierung gehören in einen eigenen isolierten Dienst.
- Die Wissensbasis stammt aus einem kontrollierten Manifest. Ladegrenzen, Formatprüfung und Prüfsummen reduzieren die Angriffsfläche. Die Eingabe einer neuen Quelle bleibt ein manueller Freigabeschritt.
- Das Modell darf Satznummern vorschlagen. Freigaben, Zustandswechsel und beliebige Datenbankabfragen stehen ihm nicht als MCP-Werkzeuge zur Verfügung.
- Technische Fehlermeldungen werden mit neutralem Text zurückgegeben. Für unerwartete Fehler müssen Protokollierung und Monitoring der jeweiligen Umgebung separat geprüft werden.

## Betriebsarten

`demo` erlaubt Rollenwechsel über `X-Demo-Role`. Jeder lokale Nutzer kann jede Rolle wählen. Der Server darf in dieser Konfiguration ausschließlich lokal erreichbar sein. Eine Demo-Rolle weist keine persönliche Identität nach.

`protected` verlangt pro Rolle einen getrennten, zufälligen, mindestens 32 Zeichen langen Dienstschlüssel aus der lokalen Umgebungsvariable `PT_ROLE_KEYS` oder aus Key Vault. Der Header lautet `Authorization: Bearer …`. In Azure erfolgt der Zugriff auf Key Vault, Blob und Modellressourcen per Managed Identity. Die Anwendung lädt die Rollenschlüssel beim Start. Änderungen erfordern eine neue Revision oder einen Neustart.

Die vier Rollenschlüssel sind ein Technikkonzept für ein isoliertes Labor. Sie erlauben keine individuelle Zuordnung. Für echte Arbeitsabläufe wären persönliche Anmeldung, nachvollziehbare Identitäten, rollen- und dokumentabhängige Rechte, Mandantentrennung und eine unabhängige Freigabe erforderlich. Alle Rollen im Demonstrator können die freigegebenen synthetischen Daten lesen.

## Vor einer denkbaren Pilotierung

Datenkategorien, Zwecke, Zuständigkeiten und Aufbewahrung fachlich festlegen. Datenschutz und Informationssicherheit in die Bewertung der Architektur, Dienstanbieter, Standorte, Vertragsgrundlagen, Zugriffskonzepte, Löschprozesse und möglicher Folgenabschätzungen einbeziehen. Testweise ausschließlich freigegebene synthetische Daten einsetzen. Die Azure-Variante kann sowohl Fragen als auch Quellenabschnitte an Modellendpunkte übertragen. Dafür ist eine separate Entscheidung erforderlich.
