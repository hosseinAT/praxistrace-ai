"""Rebuild the synthetic source pack without creator metadata or timestamps."""

import hashlib
import io
import json
from pathlib import Path

from pypdf import PdfReader, PdfWriter
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen.canvas import Canvas

ROOT = Path(__file__).resolve().parents[1] / "data"


def render(code: str, title: str, pages: list[list[str]]) -> bytes:
    stream = io.BytesIO()
    canvas = Canvas(stream, pagesize=A4, invariant=True, pageCompression=1)
    for n, (heading, *paragraphs) in enumerate(pages, start=1):
        canvas.setFillColorRGB(0.06, 0.17, 0.27)
        canvas.rect(0, 735, 596, 110, fill=1, stroke=0)
        canvas.setFillColorRGB(0.56, 0.92, 0.85)
        canvas.setFont("Helvetica-Bold", 11)
        canvas.drawString(46, 800, "PRAXISTRACE   /   TESTLABOR")
        canvas.setFillColorRGB(1, 1, 1)
        canvas.setFont("Helvetica", 22)
        canvas.drawString(46, 760, title)
        canvas.setFillColorRGB(0.05, 0.26, 0.32)
        canvas.setFont("Helvetica-Bold", 19)
        canvas.drawString(46, 670, heading)
        y = 615
        for label, block in zip(("PRÜFSCHRITT", "NACHWEIS UND GRENZEN"), paragraphs, strict=True):
            canvas.setFillColorRGB(0.03, 0.43, 0.4)
            canvas.setFont("Helvetica-Bold", 10)
            canvas.drawString(46, y, label)
            canvas.setFillColorRGB(0.13, 0.21, 0.28)
            canvas.setFont("Helvetica", 13)
            y -= 32
            for line in simpleSplit(block, "Helvetica", 13, 490):
                canvas.drawString(46, y, line)
                y -= 23
            y -= 55
        assert y > 75
        canvas.setFont("Helvetica", 10)
        canvas.drawString(46, 52, f"SYNTHETISCH   /   {code}    •    VERSION 1.0")
        canvas.drawRightString(548, 52, f"SEITE {n} / {len(pages)}")
        canvas.showPage()
    canvas.save()
    target = io.BytesIO()
    writer = PdfWriter()
    for page in PdfReader(stream).pages:
        writer.add_page(page)
    writer.metadata = None
    writer.write(target)
    return target.getvalue()


def build() -> None:
    docs = []

    def add(key: str, title: str, team: str, path: str) -> None:
        digest = hashlib.sha256((ROOT / path).read_bytes()).hexdigest()
        docs.append(dict(id=key, title=title, area=team, path=path, sha256=digest))

    for key, title, area, pages in json.loads((ROOT / "handbook.json").read_text(encoding="utf-8")):
        path = f"manuals/{key}.pdf"
        (ROOT / path).write_bytes(render(key, title, pages))
        add(key, title, area, path)
    add("REL", "Freigabeprotokoll", "product", "protocols/release.md")
    add("DEV", "Entwicklungsprotokoll", "dev", "protocols/interface.md")
    add("PM", "Produktentscheidungen", "product", "protocols/product.md")
    (ROOT / "manifest.json").write_text(
        json.dumps(docs, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    build()
