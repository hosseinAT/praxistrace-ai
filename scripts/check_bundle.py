"""Check tracked or staged files before distribution. No network calls."""

import argparse
import json
import re
import sys
import zipfile
from pathlib import Path

from pypdf import PdfReader

OMIT = {
    ".git",
    ".terraform",
    ".mypy_cache",
    ".venv",
    ".pytest_cache",
    ".ruff_cache",
    "__pycache__",
    "runtime",
    "artifacts",
    "models",
    "build",
    "dist",
    ".idea",
    ".vscode",
}
BAD_SUFFIXES = {
    ".tfstate",
    ".tfvars",
    ".db",
    ".sqlite3",
    ".pem",
    ".pfx",
    ".key",
    ".log",
    ".pyc",
    ".tfplan",
}
LABEL = re.compile(r"(?im)^\s*(?:author[s]?|creator|maintainers?|verfasser|autor(?:en)?)\s*[:=]")
ADDRESS = re.compile(r"(?i)\b[\w.+-]+@[\w.-]+\.[a-z]{2,}\b")
SECRET = re.compile(
    r"(?:\bgh[pousr]_[0-9A-Za-z]{30,}|-----BEGIN [A-Z ]*PRIVATE KEY-----|sk-[A-Za-z0-9_-]{30,})"
)


def files(root: Path) -> list[Path]:
    result = []
    for path in root.rglob("*"):
        rel = path.relative_to(root)
        if set(rel.parts) & OMIT or any(s.endswith(".egg-info") for s in rel.parts):
            continue
        if path.is_symlink():
            raise ValueError(f"Unexpected symlink {rel}")
        if (
            not path.is_file()
            or path.name.startswith(".coverage")
            or path.name in {"coverage.xml", ".DS_Store"}
        ):
            continue
        if path.suffix in BAD_SUFFIXES or (
            path.name.startswith(".env") and path.name != ".env.example"
        ):
            raise ValueError(f"Unexpected local file {rel}")
        result.append(path)
    return sorted(result)


def scan(path: Path) -> None:
    if path.suffix == ".pdf":
        doc = PdfReader(path)
        if doc.metadata or doc.xmp_metadata:
            raise ValueError(f"Unexpected PDF metadata in {path}")
        text = "\n".join(p.extract_text() for p in doc.pages)
    else:
        text = path.read_text(encoding="utf-8")
    if LABEL.search(text) or SECRET.search(text):
        raise ValueError(f"Unexpected credit field or credential in {path}")
    if any(not m[0].endswith(".invalid") for m in ADDRESS.finditer(text)):
        raise ValueError(f"Unexpected contact detail in {path}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--zip", type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    items = files(root)
    for path in items:
        scan(path)
    if args.zip:
        if args.zip.resolve().is_relative_to(root):
            sys.exit("Write the archive outside the project.")
        with zipfile.ZipFile(
            args.zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9
        ) as archive:
            for path in items:
                archive.write(path, "praxistrace-ai/" + path.relative_to(root).as_posix())
    print(
        json.dumps(
            {"files": len(items), "pdf": sum(p.suffix == ".pdf" for p in items), "result": "passed"}
        )
    )


if __name__ == "__main__":
    main()
