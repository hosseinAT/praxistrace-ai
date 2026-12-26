"""Execute the full happy path against an already-running local sandbox."""

import base64
from uuid import uuid4

import httpx


def main() -> None:
    with httpx.Client(base_url="http://127.0.0.1:8040/v1/", timeout=60, trust_env=False) as api:
        assert api.get("info").raise_for_status().json()["mode"] == "demo"
        payload = {
            "resourceType": "DocumentReference",
            "status": "current",
            "content": [
                {
                    "attachment": {
                        "contentType": "text/plain",
                        "data": base64.b64encode(b"%PDF-1.7\n% demo").decode(),
                    }
                }
            ],
        }
        result = api.post("inspect", json=payload).raise_for_status().json()
        error = result["issue"][0]["details"]["text"].split()[0]
        assert error == "IMP-415"
        ticket = (
            api.post("tickets", json={"event_id": "EVT-" + uuid4().hex[:16].upper(), "code": error})
            .raise_for_status()
            .json()
        )
        tid = ticket["id"]
        for role, action in (("support", "propose"), ("qa", "approve"), ("ops", "close")):
            ticket = (
                api.post(
                    f"tickets/{tid}/transition",
                    headers={"X-Demo-Role": role},
                    json={"action": action, "version": ticket["version"]},
                )
                .raise_for_status()
                .json()
            )
            print(tid, role, ticket["status"])
        assert ticket["status"] == "closed" and ticket["version"] == 4
        for citation in ticket["citations"]:
            passage = api.get("sources/" + citation["id"]).raise_for_status().json()
            assert citation["quote"] in passage["text"]
            print(citation["quote"], passage["id"])


if __name__ == "__main__":
    main()
