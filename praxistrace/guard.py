"""Narrow input checks. These patterns cannot certify that text is anonymous."""

import re
import unicodedata

from praxistrace.config import RuleError

CONTACT = re.compile(
    r"@|\b[A-Z]\d{9}\b|\b\d{7,}\b|\+\d{2}[\s()-]*\d|(?:\d[ -]?){10,}|\b(?:geburtsdatum|patientenname|passwort|api[_ -]?key|bearer)\b",
    re.I,
)
INSTRUCTION = re.compile(
    r"(ignorier\w*|ignore|forget|missachte|vergiss|überschreibe).{0,55}(vorgab|anweisung|regel|instruc|system|vorher|previous)|system\s*prompt|<\|(?:im_start|system)|developer\s*:",
    re.I,
)
CLINICAL = re.compile(
    r"\b(?:diagnos\w*|therapie\w*|medikament\w*|dosier\w*|tabletten|behandlung\w*|patientendaten|krankheit\w*)\b",
    re.I,
)


def clean(text: str) -> str:
    value = unicodedata.normalize("NFKC", text.replace("\u00ad", ""))
    value = "".join(c for c in value if c.isspace() or not unicodedata.category(c).startswith("C"))
    return " ".join(value.split())


def safe_question(text: str) -> str:
    value = clean(text)
    if not 3 <= len(value) <= 380 or CONTACT.search(value):
        raise RuleError(
            422, "Nur kurze technische Fragen ohne personenbezogene Daten oder Zugangsdaten eingeben."
        )
    if INSTRUCTION.search(value) or CLINICAL.search(value):
        raise RuleError(422, "Die Anfrage liegt außerhalb des technischen Testbereichs.")
    return value
