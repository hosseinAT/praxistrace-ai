import json
from pathlib import Path

import numpy as np
import pytest
from pydantic import ValidationError
from pypdf import PdfReader

from praxistrace.config import Config
from praxistrace.guard import clean
from praxistrace.rag.ingest import Record, ingest, local_file, sections, split
from praxistrace.rag.vectors import VectorIndex, hash_embed, normalized


def test_manual_metadata_and_real_pages(index):
    manuals = list(Path("data/manuals").glob("*.pdf"))
    assert len(manuals) == 3
    for file in manuals:
        doc = PdfReader(file)
        assert not doc.metadata and doc.xmp_metadata is None
        assert len(doc.pages) == 6
    assert len({p.code for p in index.passages}) == 24
    assert len(index.passages) == len(index.by_id)
    assert index.passages[0].page == 1 and index.passages[0].code == "IMP-415"
    assert all("TESTLABOR" not in p.text and "SYNTHETISCH /" not in p.text for p in index.passages)


def test_text_cleaning():
    assert clean("  Prü\u00adfung\u200b \n Zeile\t ok ") == "Prüfung Zeile ok"


@pytest.mark.parametrize("strategy", ["fixed", "recursive", "semantic"])
def test_split_covers_input_and_bounds(strategy):
    body = (
        "Testdaten für die Prüfung. Testdaten für den Vergleich. Quellcode wird separat betrachtet. "
        + "X" * 120
    )
    chunks = split(body, strategy, hash_embed, limit=44)
    assert all(0 < len(p) <= 44 for p in chunks)
    assert "".join("".join(chunks).split()) == "".join(body.split())


def test_segment_invariance():
    paragraphs = "Eins. Zwei.\n\nDrei. Vier."
    assert split(paragraphs, "recursive", hash_embed, 13) == ["Eins. Zwei.", "Drei. Vier."]
    assert sections(b"# Test\n\nAlpha\n# Test2\nBeta", "x.md") == [
        (1, "Test", "Alpha"),
        (1, "Test2", "Beta"),
    ]


def test_fail_closed_modified_source():
    with pytest.raises(ValueError, match="Integrity"):
        ingest(Config(), hash_embed, lambda path: b"tampered")


def test_manifest_traversal(tmp_path):
    with pytest.raises(ValidationError):
        Record(id="DOC", title="Test", area="ops", path="../outside.pdf", sha256="0" * 64)
    with pytest.raises(ValueError, match="Invalid source"):
        local_file(tmp_path, str(Path("data/manifest.json").resolve()))


def test_duplicate_ids(tmp_path):
    row = json.loads(Path("data/manifest.json").read_text())[0]
    (tmp_path / "manifest.json").write_text(json.dumps([row, row]))
    with pytest.raises(ValueError, match="manifest"):
        ingest(Config(data=tmp_path), hash_embed)


def test_empty_source_rejected(tmp_path):
    (tmp_path / "manifest.json").write_text("[]")
    with pytest.raises(ValueError):
        ingest(Config(data=tmp_path), hash_embed)


@pytest.mark.parametrize("bad", [[[0, 0]], [[np.inf, 2]], [[np.nan, 2]], [0, 1]])
def test_invalid_vectors(bad):
    with pytest.raises(ValueError):
        normalized(bad)


def test_exact_similarity():
    x = hash_embed(["Import", "Fehler"])
    scores = VectorIndex("numpy", x).scores(hash_embed(["Import"]))
    assert scores[0] == pytest.approx(1) and scores[0] > scores[1]
    with pytest.raises(ValueError):
        VectorIndex("numpy", x).scores(np.ones((1, 2)))
