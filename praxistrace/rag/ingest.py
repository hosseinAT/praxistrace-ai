"""Manifest-bound local and blob ingestion. No network lookups from document text."""

import hashlib
import io
import re
from collections.abc import Callable
from pathlib import Path

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter
from pypdf import PdfReader

from praxistrace.config import Area, Config, Strategy
from praxistrace.guard import CONTACT, INSTRUCTION, clean
from praxistrace.rag.vectors import Embed

CODE = re.compile(r"\b[A-Z]{2,6}-\d{3}\b", re.I)
MAX_DOC = 4 * 1024 * 1024


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    id: str = Field(pattern="^[A-Z]{2,6}$")
    title: str = Field(min_length=1, max_length=96)
    area: Area
    path: str = Field(pattern=r"^(?:manuals|protocols)/[a-zA-Z0-9_-]+\.(?:md|pdf)$")
    sha256: str = Field(pattern="^[0-9a-f]{64}$")


class Passage(BaseModel):
    model_config = ConfigDict(frozen=True)
    id: str
    document: str
    title: str
    page: int
    section: str
    area: Area
    code: str
    text: str


def local_file(root: Path, path: str) -> bytes:
    file = (root / path).resolve(strict=True)
    if not file.is_relative_to(root.resolve()) or file.stat().st_size > MAX_DOC:
        raise ValueError("Invalid source.")
    return file.read_bytes()


def sections(raw: bytes, path: str) -> list[tuple[int, str, str]]:
    if path.endswith(".md"):
        parts = re.split(r"^# ", raw.decode("utf-8"), flags=re.M)
        return [
            (1, clean(p.split("\n", 1)[0]), p.split("\n", 1)[1].strip()) for p in parts if p.strip()
        ]
    pdf = PdfReader(io.BytesIO(raw))
    if pdf.is_encrypted or len(pdf.pages) > 64:
        raise ValueError("Unsupported PDF.")
    result = []
    for page_no, page in enumerate(pdf.pages, 1):
        lines = [clean(line) for line in page.extract_text().splitlines() if clean(line)]
        if not lines:
            raise ValueError("No text layer. OCR is outside this pipeline.")
        if lines[0] == "PRAXISTRACE / TESTLABOR":
            heading = lines[2]
            body = " ".join("\n\n" if line == "NACHWEIS UND GRENZEN" else line for line in lines[4:-2])
        else:
            heading = lines[0][:96]
            body = " ".join(lines)
        result.append((page_no, heading, body))
    return result


def sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", clean(text)) if s.strip()]


def split(text: str, strategy: Strategy, embed: Embed, limit: int = 265) -> list[str]:
    if strategy == "fixed":
        flat = clean(text)
        return [
            flat[i : i + limit].strip()
            for i in range(0, len(flat), limit)
            if flat[i : i + limit].strip()
        ]
    if strategy == "recursive":

        def divide(block: str, seps: list[str]) -> list[str]:
            block = block.strip()
            if len(block) <= limit:
                return [clean(block)] if block else []
            if not seps:
                return [block[i : i + limit] for i in range(0, len(block), limit)]
            pieces = re.split(seps[0], block)
            result = []
            current = ""
            for piece in pieces:
                candidate = (current + " " + piece).strip()
                if len(candidate) > limit:
                    if current:
                        result.append(clean(current))
                    current = ""
                    if len(piece) > limit:
                        result.extend(divide(piece, seps[1:]))
                        continue
                current = (current + " " + piece).strip()
            if current:
                result.append(clean(current))
            return result

        return divide(text, [r"\n\s*\n", r"(?<=[.!?])\s+", r"\s+"])
    units = sentences(text)
    if not units:
        return []
    matrix = embed(units)
    similarities = np.sum(matrix[:-1] * matrix[1:], axis=1)
    threshold = float(np.quantile(similarities, 0.3)) if len(similarities) else 0
    groups = [units[0]]
    for i, unit in enumerate(units[1:]):
        if similarities[i] <= threshold or len(groups[-1]) + len(unit) + 1 > limit:
            groups.append(unit)
        else:
            groups[-1] += " " + unit
    return [part for group in groups for part in split(group, "recursive", embed, limit)]


def ingest(cfg: Config, embed: Embed, reader: Callable[[str], bytes] | None = None) -> list[Passage]:
    manifest = TypeAdapter(list[Record]).validate_json((cfg.data / "manifest.json").read_bytes())
    if not manifest or len(manifest) != len({d.id for d in manifest}):
        raise ValueError("Invalid manifest.")
    if cfg.blob_url and not reader:
        from praxistrace.integrations.azure import blob_reader

        reader = blob_reader(cfg)
    passages = []
    for doc in manifest:
        raw = reader(doc.path) if reader else local_file(cfg.data, doc.path)
        if len(raw) > MAX_DOC or hashlib.sha256(raw).hexdigest() != doc.sha256:
            raise ValueError("Integrity check failed: " + doc.id)
        for page, heading, body in sections(raw, doc.path):
            combined = clean(doc.title + " " + heading + " " + body)
            if not clean(body) or CONTACT.search(combined) or INSTRUCTION.search(combined):
                raise ValueError("Source requires review: " + doc.id)
            found = CODE.search(heading)
            code = found[0].upper() if found else doc.id
            for index, chunk in enumerate(split(body, cfg.chunking, embed)):
                digest = hashlib.sha256((heading + "\n" + chunk).encode()).hexdigest()[:12]
                uid = f"{doc.id}-{page}-{index}-{digest}"
                passages.append(
                    Passage(
                        id=uid,
                        document=doc.id,
                        title=doc.title,
                        page=page,
                        section=heading,
                        area=doc.area,
                        code=code,
                        text=chunk,
                    )
                )
    if not passages or len(passages) != len({p.id for p in passages}):
        raise ValueError("Empty or duplicate passages.")
    return passages
