import json
import secrets
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from praxistrace.api import create_app
from praxistrace.config import RuleError
from praxistrace.store import Change, Create


def change(client, role, action, version, **extra):
    return client.post(
        "/v1/tickets/1/transition",
        json=dict(version=version, action=action, **extra),
        headers={"X-Demo-Role": role},
    )


def test_end_to_end_and_history(client):
    assert client.get("/healthz").json()["status"] == "ok"
    assert client.get("/").status_code == 200
    assert client.get("/v1/info").json()["documents"] == 6
    assert client.get("/v1/tickets/1").json()["status"] == "open"
    assert change(client, "ops", "close", 1).status_code == 409
    draft = change(client, "support", "propose", 1).json()
    assert draft["status"] == "review" and draft["citations"]
    assert change(client, "support", "approve", 2).status_code == 403
    assert change(client, "qa", "return", 2).status_code == 422
    assert change(client, "qa", "return", 2, reason="repeat_test").json()["status"] == "returned"
    assert change(client, "support", "propose", 3).json()["version"] == 4
    assert change(client, "qa", "approve", 2).status_code == 409
    assert change(client, "qa", "approve", 4).json()["status"] == "approved"
    assert change(client, "ops", "close", 5).json()["status"] == "closed"
    assert change(client, "ops", "close", 6).status_code == 409
    history = client.get("/v1/tickets/1/events").json()
    assert [row["version"] for row in history] == list(range(1, 7))
    assert history[2]["reason"] == "repeat_test"
    assert len(client.get("/v1/tickets?state=closed").json()) == 1
    assert client.get("/v1/summary").json()["returns"] == 1


def test_stale_evidence_blocked(client):
    change(client, "support", "propose", 1)
    app = client.app.state.workspace
    app.search.by_id.clear()
    assert change(client, "qa", "approve", 2).status_code == 409
    assert change(client, "qa", "return", 2, reason="missing_evidence").status_code == 200


def test_duplicate_delivery(client):
    req = {"event_id": "EVT-88776655", "code": "IMP-415"}
    t = client.post("/v1/tickets", json=req).json()
    assert client.post("/v1/tickets", json=req).json() == t
    assert client.post("/v1/tickets", json=req | {"code": "OPS-503"}).status_code == 409
    assert client.post("/v1/tickets", json=req | {"code": "OPS-999"}).status_code == 422
    assert client.post("/v1/tickets", json=req, headers={"X-Demo-Role": "product"}).status_code == 403


def test_concurrent_proposals(client):
    workspace = client.app.state.workspace

    def propose(_):
        try:
            workspace.change(1, "support", Change(version=1, action="propose"))
            return 200
        except RuleError as exc:
            return exc.status

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(propose, range(2))) == [200, 409]
    assert len(workspace.store.history(1)) == 2


def test_parallel_inserts(client):
    store = client.app.state.workspace.store

    def insert(_):
        return store.create(Create(code="OPS-401", event_id="EVT-BBBBBBAA"), "support").id

    with ThreadPoolExecutor(max_workers=4) as pool:
        assert len(set(pool.map(insert, range(8)))) == 1


def test_trace_feedback_and_purge(client):
    q = "Was tun bei IMP-415?"
    a = client.post("/v1/ask", json={"text": q}).json()
    k = a["request_id"]
    assert client.get("/v1/sources/" + a["citations"][0]["id"]).status_code == 200
    assert client.post("/v1/search", json={"text": q}).json()[0]["source"]["code"] == "IMP-415"
    assert client.post("/v1/feedback/" + k, json={"rating": "helpful"}).status_code == 200
    assert client.post("/v1/feedback/" + k, json={"rating": "incomplete"}).status_code == 200
    assert (
        client.post(
            "/v1/feedback/" + k, json={"rating": "helpful"}, headers={"X-Demo-Role": "ops"}
        ).status_code
        == 404
    )
    s = client.app.state.workspace.store
    assert s.summary()["feedback"] == {"incomplete": 1}
    with s.db(True) as conn:
        dump = "\n".join(conn.iterdump())
        assert q not in dump and a["answer"] not in dump
        conn.execute("UPDATE traces SET created=1")
    assert s.purge() == 1 and not s.summary()["feedback"]
    assert len(s.tickets()) == 10
    with pytest.raises(ValueError):
        s.purge(0)


def test_validation_never_echoes_body(client):
    marker = "not-public" * 45
    res = client.post("/v1/ask", json={"text": marker})
    assert res.status_code == 422 and marker not in res.text
    assert client.post("/v1/ask", content="invalid").status_code == 415
    assert client.post("/v1/ask", json={"text": "x" * 33000}).status_code == 413
    assert (
        client.post(
            "/v1/ask", json={"text": "IMP-415"}, headers={"Sec-Fetch-Site": "cross-site"}
        ).status_code
        == 403
    )
    assert client.get("/v1/info", headers={"X-Demo-Role": "admin"}).status_code == 403
    assert client.get("/v1/tickets/999").status_code == 404
    assert client.get("/v1/sources/missing").status_code == 404


def test_protected_requires_keys_and_ignores_role_header(cfg, monkeypatch):
    cfg = cfg.model_copy(update={"mode": "protected"})
    monkeypatch.delenv("PT_ROLE_KEYS", raising=False)
    with pytest.raises(RuntimeError):
        create_app(cfg)
    keys = {r: secrets.token_urlsafe(34) for r in ["support", "qa", "product", "ops"]}
    monkeypatch.setenv("PT_ROLE_KEYS", json.dumps(keys))
    with TestClient(create_app(cfg)) as client:
        assert client.get("/").status_code == 404
        assert client.get("/openapi.json").status_code == 404
        assert client.get("/v1/info", headers={"X-Demo-Role": "qa"}).status_code == 401
        headers = {"Authorization": "Bearer " + keys["support"], "X-Demo-Role": "ops"}
        assert client.get("/v1/info", headers=headers).json()["role"] == "support"
        assert client.get("/v1/tickets", headers=headers).json() == []


def test_openapi_contract(client):
    paths = client.get("/openapi.json").json()["paths"]
    assert "/v1/ask" in paths and "/v1/inspect" in paths and "/v1/tickets/{tid}/transition" in paths
