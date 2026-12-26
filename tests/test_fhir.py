from base64 import b64encode

import pytest

from praxistrace.fhir import inspect_resource


def fixture():
    return {
        "resourceType": "DocumentReference",
        "status": "current",
        "content": [
            {
                "attachment": {
                    "contentType": "application/pdf",
                    "data": b64encode(b"%PDF-1.7\n% demo").decode(),
                }
            }
        ],
    }


def test_positive_does_not_write(client):
    before = client.get("/v1/tickets").json()
    result = client.post("/v1/inspect", json=fixture()).json()
    assert result["resourceType"] == "OperationOutcome"
    assert result["issue"][0]["severity"] == "information"
    assert before == client.get("/v1/tickets").json()


@pytest.mark.parametrize(
    ("patch", "expected"),
    [
        ({"url": "https://invalid.example/"}, "IMP-460"),
        ({"size": 8388609}, "IMP-413"),
        ({"size": False}, "IMP-413"),
        ({"data": "not base64"}, "IMP-422"),
        ({"data": "QUJD"}, "IMP-415"),
        ({"contentType": "text/plain"}, "IMP-415"),
        ({"data": "x" * 9000}, "IMP-422"),
        ({"data": None}, "IMP-422"),
    ],
)
def test_bad_attachment(patch, expected):
    msg = fixture()
    msg["content"][0]["attachment"].update(patch)
    result = inspect_resource(msg)
    assert result.issue[0].details["text"].startswith(expected)
    assert result.issue[0].expression[0].startswith("DocumentReference.content[0].attachment")
    assert "invalid.example" not in result.model_dump_json()


@pytest.mark.parametrize(
    ("patch", "expected"),
    [
        ({"resourceType": "Bundle"}, "DEV-301"),
        ({"status": "superseded"}, "IMP-410"),
        ({"content": [{}]}, "IMP-422"),
        ({"content": []}, "IMP-422"),
        ({"content": [None]}, "IMP-422"),
    ],
)
def test_bad_structure(patch, expected):
    assert inspect_resource(fixture() | patch).issue[0].details["text"].startswith(expected)


def test_ticket_for_failed_preflight(client):
    sample = fixture()
    del sample["content"][0]["attachment"]["contentType"]
    failed = client.post("/v1/inspect", json=sample).json()
    code = failed["issue"][0]["details"]["text"].split()[0]
    t = client.post("/v1/tickets", json={"event_id": "EVT-ABABABAB", "code": code}).json()
    assert t["code"] == "IMP-415" and t["team"] == "Support"
