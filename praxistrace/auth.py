"""Local role sandbox or explicit protected service tokens."""

import json
import os
import secrets
from typing import cast

from fastapi import Request

from praxistrace.config import ROLES, Config, Role, RuleError


class Gate:
    def __init__(self, cfg: Config):
        self.demo = cfg.mode == "demo"
        self.keys: dict[Role, str] = {}
        if self.demo:
            return
        if cfg.vault_url:
            from praxistrace.integrations.azure import get_keys

            raw = get_keys(cfg)
        else:
            raw = os.getenv("PT_ROLE_KEYS", "{}")
        try:
            keys = json.loads(raw)
            if (
                not isinstance(keys, dict)
                or set(keys) != set(ROLES)
                or not all(
                    isinstance(s, str)
                    and s.isascii()
                    and len(s) >= 32
                    and not any(c.isspace() for c in s)
                    for s in keys.values()
                )
                or len(set(keys.values())) != len(ROLES)
            ):
                raise ValueError
        except ValueError:
            raise RuntimeError("Protected mode requires four distinct role keys.") from None
        self.keys = keys

    def resolve(self, request: Request) -> Role:
        if self.demo:
            role = request.headers.get("x-demo-role", "support")
            if role not in ROLES:
                raise RuleError(403, "Unbekannte Rolle.")
            return cast(Role, role)
        value = request.headers.get("authorization", "")
        for role, secret in self.keys.items():
            if secrets.compare_digest(value.encode(), ("Bearer " + secret).encode()):
                return role
        raise RuleError(401, "Dienstzugang erforderlich.")
