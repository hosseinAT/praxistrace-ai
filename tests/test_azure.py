"""Offline contract checks only. The real Azure identity endpoint is never called."""

import json
from types import SimpleNamespace
from unittest.mock import Mock

import httpx
import numpy as np
import pytest
from pydantic import ValidationError

from praxistrace.config import Config
from praxistrace.integrations import azure


@pytest.mark.parametrize(
    "endpoint",
    [
        "http://example.openai.azure.com",
        "https://invalid.example",
        "https://test.openai.azure.com/redirect",
        "https://test.openai.azure.com.invalid.example",
    ],
)
def test_endpoint_guard(endpoint):
    with pytest.raises(ValidationError):
        Config(azure_endpoint=endpoint)


def cloud():
    return Config(
        mode="protected",
        allow_cloud=True,
        client_id="test",
        generator="azure",
        azure_endpoint="https://test.openai.azure.com/",
    )


@pytest.mark.extras
def test_chat_embeddings_and_order(monkeypatch):
    pytest.importorskip("azure.core")
    cred = Mock()
    cred.get_token.return_value = SimpleNamespace(token="synthetic")
    monkeypatch.setattr(azure, "credential", lambda cfg: cred)

    def mock(req):
        assert req.headers["authorization"] == "Bearer synthetic"
        payload = json.loads(req.content)
        if req.url.path == "/openai/v1/embeddings":
            assert payload["model"] == "embedding"
            return httpx.Response(
                200,
                json={
                    "data": [
                        {"index": 1, "embedding": [0.0, 4.0]},
                        {"index": 0, "embedding": [3.0, 0.0]},
                    ]
                },
            )
        assert req.url.path == "/openai/v1/chat/completions"
        assert payload["response_format"]["type"] == "json_object"
        return httpx.Response(200, json={"choices": [{"message": {"content": '{"ids":[1]}'}}]})

    client = azure.AzureAI(cloud(), httpx.MockTransport(mock))
    assert np.allclose(client.embed(["a", "b"]), np.eye(2))
    assert client.complete([]) == '{"ids":[1]}'
    cred.get_token.assert_called_with(azure.SCOPE)


@pytest.mark.extras
@pytest.mark.parametrize("status", [401, 429, 503])
def test_azure_failure(status, monkeypatch):
    pytest.importorskip("azure.core")
    cred = Mock()
    cred.get_token.return_value = SimpleNamespace(token="synthetic")
    monkeypatch.setattr(azure, "credential", lambda cfg: cred)
    ai = azure.AzureAI(
        cloud(), httpx.MockTransport(lambda req: httpx.Response(status, text="restricted"))
    )
    with pytest.raises(RuntimeError, match="Azure operation failed") as err:
        ai.complete([])
    assert "restricted" not in str(err.value)


@pytest.mark.extras
def test_blob_and_vault_mocks(monkeypatch):
    blob = pytest.importorskip("azure.storage.blob")
    vault = pytest.importorskip("azure.keyvault.secrets")
    monkeypatch.setattr(azure, "credential", lambda cfg: object())
    storage, kv = Mock(), Mock()
    monkeypatch.setattr(blob, "ContainerClient", storage)
    monkeypatch.setattr(vault, "SecretClient", kv)
    storage.return_value.download_blob.return_value.readall.return_value = b"synthetic"
    kv.return_value.get_secret.return_value.value = "mock-result"
    assert azure.blob_reader(cloud())("manuals/DOC.pdf") == b"synthetic"
    storage.return_value.download_blob.assert_called_with(
        "manuals/DOC.pdf", offset=0, length=azure.MAX_DOC + 1
    )
    assert azure.get_keys(cloud()) == "mock-result"
    kv.return_value.get_secret.assert_called_once_with("role-keys")
