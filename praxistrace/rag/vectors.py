"""Normalised embeddings with interchangeable exact and ANN vector search."""

import hashlib
import re
from collections.abc import Callable
from typing import Any
from uuid import uuid4

import numpy as np

from praxistrace.config import Backend, Config

type Embed = Callable[[list[str]], np.ndarray]


def normalized(values: Any) -> np.ndarray:
    x = np.asarray(values, dtype=np.float32)
    if x.ndim != 2 or not np.isfinite(x).all():
        raise ValueError("Invalid vector batch.")
    norms = np.linalg.norm(x, axis=1, keepdims=True)
    if np.any(norms == 0):
        raise ValueError("Empty embedding.")
    return np.ascontiguousarray(x / norms)


def hash_embed(texts: list[str]) -> np.ndarray:
    """Character trigrams. Cheap offline baseline, not a trained semantic model."""
    matrix = np.zeros((len(texts), 2048), dtype=np.float32)
    for row, text in enumerate(texts):
        words = re.findall(r"[\w-]+", text.casefold())
        for word in words or ["?"]:
            padded = "^" + word + "$"
            for pos in range(len(word)):
                digest = hashlib.blake2b(padded[pos : pos + 3].encode(), digest_size=2).digest()
                matrix[row, int.from_bytes(digest, "little") % 2048] += 1
    return normalized(matrix)


def encoder(cfg: Config) -> Embed:
    if cfg.encoder == "sentence":
        from sentence_transformers import SentenceTransformer

        model = SentenceTransformer(
            str(cfg.sentence_dir.resolve()),
            device="cpu",
            local_files_only=True,
            trust_remote_code=False,
            model_kwargs={"use_safetensors": True},
        )
        return lambda texts: normalized(model.encode(texts, show_progress_bar=False))
    if cfg.encoder == "azure":
        from praxistrace.integrations.azure import AzureAI

        return AzureAI(cfg).embed
    return hash_embed


class VectorIndex:
    def __init__(self, backend: Backend, vectors: np.ndarray):
        self.backend = backend
        self.matrix = normalized(vectors)
        self.size = len(vectors)
        self.index: Any = None
        if backend == "faiss":
            import faiss

            self.index = faiss.IndexFlatIP(vectors.shape[1])
            self.index.add(self.matrix)
        if backend == "chroma":
            import chromadb
            from chromadb.config import Settings

            self.client = chromadb.EphemeralClient(settings=Settings(anonymized_telemetry=False))
            self.index = self.client.create_collection(
                "pt-" + uuid4().hex, metadata={"hnsw:space": "cosine"}, embedding_function=None
            )
            self.index.add(ids=[str(n) for n in range(self.size)], embeddings=self.matrix.tolist())

    def scores(self, vector: np.ndarray) -> dict[int, float]:
        x = normalized(vector)
        if x.shape != (1, self.matrix.shape[1]):
            raise ValueError("Incompatible query vector.")
        if self.backend == "faiss":
            scores, idx = self.index.search(x, self.size)
            return {int(i): float(s) for i, s in zip(idx[0], scores[0], strict=True) if i >= 0}
        if self.backend == "chroma":
            out = self.index.query(
                query_embeddings=x.tolist(), n_results=self.size, include=["distances"]
            )
            return {
                int(i): 1 - float(d) for i, d in zip(out["ids"][0], out["distances"][0], strict=True)
            }
        return {i: float(v) for i, v in enumerate(self.matrix @ x[0])}
