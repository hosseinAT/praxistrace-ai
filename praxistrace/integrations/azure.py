"""Azure OpenAI v1, Blob and Key Vault via user-assigned managed identity only."""

from collections.abc import Callable
from typing import Any

import httpx
import numpy as np

from praxistrace.config import Config
from praxistrace.rag.generate import Messages
from praxistrace.rag.ingest import MAX_DOC
from praxistrace.rag.vectors import normalized

SCOPE = "https://cognitiveservices.azure.com/.default"


def credential(cfg: Config) -> Any:
    from azure.identity import ManagedIdentityCredential

    if not cfg.allow_cloud or not cfg.client_id or cfg.mode != "protected":
        raise RuntimeError("Managed identity is disabled.")
    return ManagedIdentityCredential(client_id=cfg.client_id)


def get_keys(cfg: Config) -> str:
    from azure.keyvault.secrets import SecretClient

    client = SecretClient(vault_url=cfg.vault_url, credential=credential(cfg))
    return str(client.get_secret("role-keys").value)


def blob_reader(cfg: Config) -> Callable[[str], bytes]:
    from azure.storage.blob import ContainerClient

    client = ContainerClient(
        account_url=cfg.blob_url, container_name="knowledge", credential=credential(cfg)
    )

    def read(path: str) -> bytes:
        return bytes(client.download_blob(path, offset=0, length=MAX_DOC + 1).readall())

    return read


class AzureAI:
    def __init__(self, cfg: Config, transport: httpx.BaseTransport | None = None):
        self.cfg = cfg
        self.identity = credential(cfg)
        self.transport = transport

    def send(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        from azure.core.exceptions import AzureError

        try:
            token = self.identity.get_token(SCOPE).token
            url = self.cfg.azure_endpoint.rstrip("/") + "/openai/v1/" + path
            with httpx.Client(
                timeout=httpx.Timeout(30, connect=5), transport=self.transport, trust_env=False
            ) as client:
                response = client.post(url, json=body, headers={"Authorization": "Bearer " + token})
                response.raise_for_status()
                result = response.json()
                if not isinstance(result, dict):
                    raise ValueError
                return result
        except (AzureError, httpx.HTTPError, ValueError) as exc:
            raise RuntimeError("Azure operation failed") from exc

    def embed(self, texts: list[str]) -> np.ndarray:
        vectors: list[list[float]] = []
        try:
            for start in range(0, len(texts), 32):
                batch = texts[start : start + 32]
                data = self.send(
                    "embeddings", {"model": self.cfg.embedding_deployment, "input": batch}
                )["data"]
                rows = sorted(data, key=lambda d: d["index"])
                if [d["index"] for d in rows] != list(range(len(batch))):
                    raise ValueError
                vectors.extend(d["embedding"] for d in rows)
            return normalized(vectors)
        except (KeyError, TypeError, ValueError) as exc:
            raise RuntimeError("Invalid embedding response.") from exc

    def complete(self, messages: Messages) -> str:
        body = {
            "model": self.cfg.chat_deployment,
            "messages": messages,
            "response_format": {"type": "json_object"},
            "temperature": 0,
            "max_completion_tokens": 80,
        }
        try:
            return str(self.send("chat/completions", body)["choices"][0]["message"]["content"])
        except (KeyError, IndexError, TypeError) as exc:
            raise RuntimeError("Invalid completion response.") from exc
