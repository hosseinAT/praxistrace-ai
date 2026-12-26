"""Bounded local assistant. Tool order and permissions stay in code."""

import asyncio
import json
import sys
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from pydantic import BaseModel

from praxistrace.config import Config
from praxistrace.rag.generate import Answer, Assistant
from praxistrace.rag.ingest import Passage
from praxistrace.rag.retrieve import Hit, Question, Search
from praxistrace.store import Ticket


class Brief(BaseModel):
    ticket: Ticket
    affected_open: int | None
    history_length: int
    answer: Answer
    next_step: str


async def triage(config: Config, tid: int) -> Brief:
    """Get read-only MCP evidence, compare to the local manifest, then select sentences."""
    if config.mode != "demo" or config.allow_cloud or tid < 1:
        raise ValueError("Use a positive local test ticket ID.")
    # Only the parent needs the text generation model. The child serves retrieval and SQL.
    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "praxistrace", "mcp"],
        env={
            "PT_MODE": "demo",
            "PT_DATA": str(config.data.resolve()),
            "PT_DB": str(config.db.resolve()),
            "PT_CHUNKING": config.chunking,
            "PT_ENCODER": config.encoder,
            "PT_SENTENCE_DIR": str(config.sentence_dir.resolve()),
            "PT_BACKEND": config.backend,
            "PYTHONUTF8": "1",
        },
    )
    index = Search(config)
    assistant = Assistant(config, index)
    async with (
        asyncio.timeout(90),
        stdio_client(params) as (read, write),
        ClientSession(read, write) as session,
    ):
        await session.initialize()
        tools = {
            tool.name
            for tool in (await session.list_tools()).tools
            if tool.annotations and tool.annotations.readOnlyHint
        }
        required = {"search_documents", "get_ticket", "queue_metrics", "ticket_timeline"}
        if not required <= tools:
            raise RuntimeError("Missing read-only capability.")

        async def call(tool: str, **params: Any) -> Any:
            if tool not in required:
                raise ValueError("Unknown operation.")
            result = await session.call_tool(tool, params)
            if result.isError or result.structuredContent is None:
                raise RuntimeError("MCP read failed.")
            values = result.structuredContent
            return values.get("result", values)

        ticket = Ticket.model_validate(await call("get_ticket", ticket_id=tid))
        timeline = await call("ticket_timeline", ticket_id=tid)
        if ticket.id != tid or not timeline or timeline[-1]["version"] != ticket.version:
            raise RuntimeError("Ticket changed during read.")
        question = Question(text=f"Was tun bei {ticket.code}?")
        stats = await call("queue_metrics")
        hits = [
            Hit.model_validate(item)
            for item in await call("search_documents", question=question.text, limit=3)
        ]
        for hit in hits:
            if hit.source != index.by_id.get(hit.source.id) or hit.source.code != ticket.code:
                raise RuntimeError("Source does not match local manifest.")
            doc = await session.read_resource("praxis://knowledge/" + hit.source.id)  # type: ignore[arg-type]
            item = doc.contents[0]
            if not hasattr(item, "text") or Passage.model_validate_json(item.text) != hit.source:
                raise RuntimeError("MCP source changed during retrieval.")
    answer = assistant.render(question, hits)
    steps = {
        "open": "Support prüft den Entwurf.",
        "returned": "Support überarbeitet den Entwurf.",
        "review": "QA entscheidet über die Freigabe.",
        "approved": "Betrieb prüft den Abschluss.",
        "closed": "Keine weitere Aktion.",
    }
    return Brief(
        ticket=ticket,
        history_length=len(timeline),
        affected_open=stats["codes"].get(ticket.code),
        answer=answer,
        next_step=steps[ticket.status],
    )


def run(config: Config, tid: int) -> None:
    result = asyncio.run(triage(config, tid))
    print(json.dumps(result.model_dump(), ensure_ascii=False, indent=2))
