"""Configuration fails closed on unknown profiles and accidental network use."""

import os
import re
from pathlib import Path
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, model_validator

type Role = Literal["support", "qa", "ops", "product"]
ROLES: tuple[Role, ...] = ("support", "qa", "ops", "product")
type Area = Literal["import", "qa", "ops", "product", "dev"]
type Strategy = Literal["fixed", "recursive", "semantic"]
type Backend = Literal["numpy", "faiss", "chroma"]


class Config(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    data: Path = Path("data")
    db: Path = Path("runtime/praxis.sqlite3")
    mode: Literal["demo", "protected"] = "demo"
    chunking: Strategy = "recursive"
    backend: Backend = "numpy"
    encoder: Literal["hash", "sentence", "azure"] = "hash"
    generator: Literal["extractive", "local", "azure"] = "extractive"
    pipeline: Literal["native", "frameworks"] = "native"
    sentence_dir: Path = Path("models/minilm")
    llm_dir: Path = Path("models/qwen")
    azure_endpoint: str = ""
    embedding_deployment: str = "embedding"
    chat_deployment: str = "chat"
    vault_url: str = ""
    blob_url: str = ""
    client_id: str = ""
    allow_cloud: bool = False

    @classmethod
    def from_env(cls) -> Self:
        return cls.model_validate(
            {
                k: os.environ["PT_" + k.upper()]
                for k in cls.model_fields
                if "PT_" + k.upper() in os.environ
            }
        )

    @model_validator(mode="after")
    def check_network(self) -> Self:
        cloud = "azure" in (self.encoder, self.generator)
        if (cloud or self.blob_url or self.vault_url) and (
            not self.allow_cloud or self.mode != "protected" or not self.client_id
        ):
            raise ValueError(
                "Cloud access requires protected mode, explicit opt-in and managed identity."
            )
        if cloud and not self.azure_endpoint:
            raise ValueError("PT_AZURE_ENDPOINT required")
        for host, domain in (
            (self.azure_endpoint, "openai.azure.com"),
            (self.blob_url, "blob.core.windows.net"),
            (self.vault_url, "vault.azure.net"),
        ):
            if host and not re.fullmatch(
                r"https://[a-z0-9][a-z0-9-]{1,61}\." + re.escape(domain) + "/?", host
            ):
                raise ValueError("Unexpected Azure endpoint.")
        return self


class RuleError(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status
        self.detail = detail
