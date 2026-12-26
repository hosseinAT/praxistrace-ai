import asyncio

import pytest

from praxistrace.agent import triage


def test_local_triage_reads_only(cfg):
    brief = asyncio.run(triage(cfg, 1))
    assert "application/pdf" in brief.answer.answer
    assert brief.ticket.version == 1
    assert brief.history_length == 1
    assert brief.affected_open == 1
    assert brief.next_step.startswith("Support")


def test_triage_rejects_protected(cfg):
    with pytest.raises(ValueError):
        asyncio.run(triage(cfg.model_copy(update={"mode": "protected"}), 1))
