"""BM25, vector similarity, reciprocal rank fusion and evidence checks."""

import math
import re
from collections import Counter
from typing import Literal

from pydantic import BaseModel, Field

from praxistrace.config import Area, Config
from praxistrace.guard import safe_question
from praxistrace.rag.ingest import CODE, Passage, ingest
from praxistrace.rag.vectors import Embed, VectorIndex, encoder

STOP = frozenset(
    [
        "am",
        "an",
        "auf",
        "aus",
        "beachte",
        "beachten",
        "bedeutet",
        "behandelt",
        "behebe",
        "beheben",
        "behebt",
        "bei",
        "bis",
        "bitte",
        "das",
        "dass",
        "dem",
        "den",
        "der",
        "des",
        "die",
        "diese",
        "diesen",
        "dieser",
        "ein",
        "eine",
        "einem",
        "einen",
        "einer",
        "er",
        "es",
        "fehler",
        "fehlercode",
        "für",
        "gehe",
        "genau",
        "gibt",
        "gilt",
        "haben",
        "hat",
        "helfen",
        "ich",
        "im",
        "in",
        "ist",
        "kann",
        "korrigiere",
        "lässt",
        "lösen",
        "lösung",
        "machen",
        "machst",
        "man",
        "mich",
        "mir",
        "mit",
        "muss",
        "möchte",
        "müssen",
        "nach",
        "nächsten",
        "nötig",
        "oder",
        "passiert",
        "prüfe",
        "prüfen",
        "reagiere",
        "reagieren",
        "richtig",
        "schritte",
        "sich",
        "sind",
        "soll",
        "sollen",
        "sollte",
        "tun",
        "und",
        "vom",
        "von",
        "vor",
        "vorgehen",
        "wann",
        "warum",
        "was",
        "weiter",
        "welche",
        "welchen",
        "welcher",
        "welches",
        "wenn",
        "werden",
        "wie",
        "wir",
        "wird",
        "wo",
        "zeige",
        "zu",
        "zuerst",
        "zum",
        "zur",
        "über",
    ]
)
TOKENS = re.compile(r"\w+-\d+|[\w]+", re.UNICODE)

ALIAS = {
    "getestet": "test",
    "testlauf": "test",
    "vermeiden": "verhindern",
    "vermieden": "verhindern",
    "unterbinden": "verhindern",
    "medientyp": "contenttype",
    "mime": "contenttype",
    "mimetyp": "contenttype",
    "doppelimport": "dubletten",
    "timeout": "zeitüberschreitung",
    "queue": "warteschlange",
    "speicherplatz": "speicherkapazität",
    "warten": "wartezeit",
    "größe": "größe",
    "zurückweisen": "zurückgeben",
}


def terms(text: str) -> list[str]:
    return [ALIAS.get(w, w) for w in TOKENS.findall(text.casefold()) if len(w) > 1 and w not in STOP]


class Question(BaseModel):
    text: str = Field(min_length=3, max_length=380)
    area: Area | None = None
    document: str | None = Field(default=None, pattern="^[A-Z]{2,6}$")
    k: int = Field(default=3, ge=1, le=8)


class Hit(BaseModel):
    source: Passage
    bm25: float
    similarity: float
    rank_score: float
    overlap: int


class BM25:
    def __init__(self, documents: list[str]):
        self.counts = [Counter(terms(doc)) for doc in documents]
        self.avg = sum(c.total() for c in self.counts) / len(documents) or 1
        df = Counter(t for c in self.counts for t in c)
        self.idf = {t: math.log1p((len(documents) - n + 0.5) / (n + 0.5)) for t, n in df.items()}

    def score(self, pos: int, q: set[str]) -> float:
        doc = self.counts[pos]
        k1, b = 1.45, 0.75
        denom = k1 * (1 - b + b * doc.total() / self.avg)
        return sum(
            self.idf.get(t, 0) * doc[t] * (k1 + 1) / (doc[t] + denom) for t in sorted(q) if doc[t]
        )


type SearchMode = Literal["hybrid", "dense", "bm25"]


def ranks(values: dict[int, float]) -> dict[int, int]:
    return {i: r for r, i in enumerate(sorted(values, key=lambda i: (-values[i], i)), 1)}


class Search:
    def __init__(self, cfg: Config, embed: Embed | None = None):
        self.embed = embed or encoder(cfg)
        self.passages = ingest(cfg, self.embed)
        self.by_id = {p.id: p for p in self.passages}
        docs = [f"{p.section} {p.text}" for p in self.passages]
        self.bm = BM25(docs)
        self.vectors = VectorIndex(cfg.backend, self.embed(docs))

    def find(self, query: Question, mode: SearchMode = "hybrid", rerank: bool = True) -> list[Hit]:
        text = safe_question(query.text)
        q = set(terms(text))
        codes = {v.upper() for v in CODE.findall(text)}
        if not q or len(codes) > 1:
            return []
        pool = [
            i
            for i, p in enumerate(self.passages)
            if (not query.area or p.area == query.area)
            and (not query.document or p.document == query.document)
            and (not codes or p.code in codes)
        ]
        if not pool:
            return []
        raw = self.vectors.scores(self.embed([text])) if mode != "bm25" else {}
        dense = {i: raw.get(i, 0.0) for i in pool}
        lexical = {i: self.bm.score(i, q) for i in pool}
        a = ranks({i: v for i, v in lexical.items() if v > 0})
        b = ranks(dense)
        hits = []
        for i in pool:
            p = self.passages[i]
            overlap = len(q & self.bm.counts[i].keys())
            score = 0.0
            if mode != "dense" and i in a:
                score += 1 / (30 + a[i])
            if mode != "bm25":
                score += 1 / (30 + b[i])
            if rerank:
                body = set(terms(p.text))
                content = q & body
                heading = q & set(terms(p.section))
                score += 0.026 * len(content) / len(q) + 0.009 * len(heading) / len(q)
                score += 0.01 if p.code.casefold() in content else 0
                # A heading-only match is tied across all chunks of one section.
                if heading and not content and p.code.casefold() in body:
                    score += 0.012
            hits.append(
                Hit(
                    source=p,
                    bm25=round(lexical[i], 5),
                    similarity=round(dense[i], 5),
                    rank_score=round(score, 7),
                    overlap=overlap,
                )
            )
        return sorted(hits, key=lambda hit: (-hit.rank_score, hit.source.id))[: query.k]


def supported(query: Question, hits: list[Hit]) -> bool:
    if not hits:
        return False
    q = set(terms(query.text))
    best = hits[0]
    codes = {c.upper() for c in CODE.findall(query.text)}
    if codes:
        if codes != {best.source.code}:
            return False
        rest = q - {c.casefold() for c in codes}
        return not rest or bool(rest & set(terms(best.source.section + " " + best.source.text)))
    # Require lexical corroboration even when the dense retriever is highly confident.
    return best.overlap >= min(2, len(q)) and best.overlap / max(1, len(q)) >= 0.45 and best.bm25 >= 2.0
