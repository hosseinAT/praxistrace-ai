"""Small, intentionally incomplete FHIR R4 preflight for synthetic test messages."""

import base64
import binascii
from typing import Any

from pydantic import BaseModel


class Finding(BaseModel):
    severity: str
    code: str
    details: dict[str, str]
    expression: list[str]


class Outcome(BaseModel):
    resourceType: str = "OperationOutcome"
    issue: list[Finding]


def inspect_resource(doc: dict[str, Any]) -> Outcome:
    issues: list[Finding] = []

    def report(key: str, code: str, detail: str, path: str) -> None:
        issues.append(
            Finding(
                severity="error",
                code=code,
                details={"text": key + " · " + detail},
                expression=["DocumentReference" + path],
            )
        )

    if doc.get("resourceType") != "DocumentReference":
        report("DEV-301", "structure", "DocumentReference erwartet.", "")
        return Outcome(issue=issues)
    if doc.get("status") != "current":
        report("IMP-410", "business-rule", "Nur aktuelle Referenzen im Testprofil.", ".status")
    content = doc.get("content")
    if not isinstance(content, list) or len(content) != 1 or not isinstance(content[0], dict):
        report(
            "IMP-422", "structure", "Genau ein Eintrag im lokalen Testprofil erforderlich.", ".content"
        )
        return Outcome(issue=issues)
    att = content[0].get("attachment")
    ptr = ".content[0].attachment"
    if not isinstance(att, dict):
        report("IMP-422", "required", "Anhang fehlt.", ptr)
        return Outcome(issue=issues)
    if "url" in att:
        report("IMP-460", "security", "Externe Verweise sind im Testprofil gesperrt.", ptr + ".url")
    if att.get("contentType") != "application/pdf":
        report("IMP-415", "value", "PDF-Medientyp fehlt oder weicht ab.", ptr + ".contentType")
    if "size" in att and (type(att["size"]) is not int or not 0 <= att["size"] <= 8 * 1024**2):
        report("IMP-413", "value", "Ungültige deklarierte Größe im Testprofil.", ptr + ".size")
    data = att.get("data")
    if not isinstance(data, str) or not 0 < len(data) <= 8192:
        report("IMP-422", "required", "Kleine eingebettete Testprobe erforderlich.", ptr + ".data")
    else:
        try:
            raw = base64.b64decode(data, validate=True)
            if not raw.startswith(b"%PDF-"):
                report("IMP-415", "value", "PDF-Header fehlt.", ptr + ".data")
        except (ValueError, binascii.Error):
            report("IMP-422", "invalid", "Ungültige Base64-Testprobe.", ptr + ".data")
    if not issues:
        issues.append(
            Finding(
                severity="information",
                code="informational",
                details={"text": "Lokale Vorprüfung bestanden."},
                expression=["DocumentReference"],
            )
        )
    return Outcome(issue=issues)
