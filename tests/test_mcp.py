"""Exercise the actual JSON-RPC initialization and stdio transport."""

import asyncio
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


def test_stdio_roundtrip(tmp_path):
    async def run():
        cfg = StdioServerParameters(
            command=sys.executable,
            args=["-m", "praxistrace", "mcp"],
            env={"PT_DB": str(tmp_path / "mcp.db"), "PT_MODE": "demo", "PYTHONUTF8": "1"},
        )
        async with (
            asyncio.timeout(30),
            stdio_client(cfg) as (read, write),
            ClientSession(read, write) as client,
        ):
            info = await client.initialize()
            assert info.serverInfo.name == "PraxisTrace"
            listing = await client.list_tools()
            assert {t.name for t in listing.tools} == {
                "get_ticket",
                "search_documents",
                "ticket_timeline",
                "queue_metrics",
            }
            assert all(t.annotations.readOnlyHint for t in listing.tools)
            results = await client.call_tool("search_documents", {"question": "Was tun bei IMP-415?"})
            assert not results.isError and "application/pdf" in results.content[0].text
            ticket = await client.call_tool("get_ticket", {"ticket_id": 1})
            assert "IMP-415" in ticket.content[0].text
            stats = await client.call_tool("queue_metrics", {})
            assert "states" in stats.content[0].text
            events = await client.call_tool("ticket_timeline", {"ticket_id": 1})
            assert "create" in events.content[0].text
            assert (await client.call_tool("close_ticket", {"ticket_id": 1})).isError
            prompt = await client.get_prompt("triage", {"ticket_id": "1"})
            assert len(prompt.messages) == 1
            assert len((await client.list_resource_templates()).resourceTemplates) == 1

    asyncio.run(run())
