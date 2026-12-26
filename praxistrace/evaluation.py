"""Regression dataset and benchmark runner. Timing excludes initial indexing."""

import json
from pathlib import Path
from statistics import mean
from time import perf_counter
from typing import Any

import numpy as np

from praxistrace.config import Config
from praxistrace.rag.generate import Assistant
from praxistrace.rag.retrieve import Question, Search, SearchMode, supported
from praxistrace.rag.vectors import encoder


def cases() -> list[dict[str, Any]]:
    return [
        json.loads(line)
        for line in Path("evaluation/questions.jsonl").read_text(encoding="utf-8").splitlines()
        if line
    ]


def benchmark(
    index: Search, mode: SearchMode, rerank: bool, assistant: Assistant | None
) -> dict[str, Any]:
    rows = []
    for case in cases():
        start = perf_counter()
        q = Question(text=case["q"])
        hits = index.find(q, mode, rerank)
        latency = (perf_counter() - start) * 1000
        correct = case["code"]
        rank = next((i for i, h in enumerate(hits, 1) if h.source.code == correct), 0)
        row = dict(
            id=case["id"],
            expected=correct,
            top=hits[0].source.code if hits else None,
            retrieval_ms=round(latency, 3),
            rank=rank,
            accepted=supported(q, hits),
        )
        if assistant:
            start = perf_counter()
            result = assistant.ask(q)
            row["ask_ms"] = round((perf_counter() - start) * 1000, 3)
            row["grounded"] = bool(result.citations) and all(
                c.quote in index.by_id[c.id].text for c in result.citations
            )
            row["accepted"] = result.status == "answered"
            row["match"] = bool(
                correct
                and row["accepted"]
                and case["key"].casefold() in result.answer.casefold()
                and all(index.by_id[c.id].code == correct for c in result.citations)
            )
            row["status"] = result.status
        rows.append(row)
    positive = [r for r in rows if r["expected"]]
    negative = [r for r in rows if not r["expected"]]
    accepted = [r for r in rows if r["accepted"]]
    metrics = {
        "n": len(rows),
        "answerable": len(positive),
        "negative": len(negative),
        "recall_at_1": mean(r["rank"] == 1 for r in positive),
        "recall_at_3": mean(r["rank"] > 0 for r in positive),
        "mrr_at_3": mean(1 / r["rank"] if r["rank"] else 0 for r in positive),
        "negative_rejection": mean(not r["accepted"] for r in negative),
        "retrieval_p95_ms": float(np.percentile([r["retrieval_ms"] for r in rows], 95)),
    }
    if assistant:
        metrics.update(
            answer_key_rate=mean(r["match"] for r in positive),
            exact_quote_rate=mean(r["grounded"] for r in accepted) if accepted else 0,
            ask_p50_ms=float(np.percentile([r["ask_ms"] for r in rows], 50)),
            ask_p95_ms=float(np.percentile([r["ask_ms"] for r in rows], 95)),
        )
    return {"metrics": {k: round(v, 5) for k, v in metrics.items()}, "rows": rows}


def evaluate(cfg: Config, matrix: bool = False) -> dict[str, Any]:
    embed = encoder(cfg)
    main = Search(cfg, embed)
    result = benchmark(main, "hybrid", True, Assistant(cfg, main))
    metrics = result["metrics"]
    passed = bool(
        metrics["recall_at_3"] >= 0.90
        and metrics["answer_key_rate"] >= 0.80
        and metrics["negative_rejection"] == 1.0
        and metrics["exact_quote_rate"] == 1.0
    )
    variants = []
    if matrix:
        for strategy in ("recursive", "fixed", "semantic"):
            index = (
                main
                if cfg.chunking == strategy
                else Search(cfg.model_copy(update={"chunking": strategy}), embed)
            )
            plans: list[tuple[SearchMode, bool]] = [
                ("dense", False),
                ("bm25", False),
                ("hybrid", False),
                ("hybrid", True),
            ]
            for mode, rerank in plans:
                summary = benchmark(index, mode, rerank, None)["metrics"]
                variants.append(
                    dict(
                        chunks=len(index.passages),
                        strategy=strategy,
                        mode=mode,
                        rerank=rerank,
                        **summary,
                    )
                )
    return dict(
        passed=passed,
        summary=metrics,
        config=cfg.model_dump(include={"encoder", "backend", "generator", "chunking", "pipeline"}),
        rows=result["rows"],
        matrix=variants,
    )
