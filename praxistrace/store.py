"""SQLite unit of work. All transitions and their audit records are atomic."""

import json
import sqlite3
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from praxistrace.config import Role, RuleError
from praxistrace.rag.generate import Answer, Citation
from praxistrace.rag.ingest import Passage

type State = Literal["open", "review", "approved", "returned", "closed"]
type Action = Literal["propose", "approve", "return", "close"]
type Reason = Literal["missing_evidence", "wrong_path", "repeat_test"]
type Rating = Literal["helpful", "wrong_source", "incomplete"]


class Create(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: str = Field(pattern="^[A-Z]{2,6}-[0-9]{3}$")
    event_id: str = Field(pattern=r"^EVT-[A-F0-9]{8,24}$")


class Change(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: int = Field(ge=1)
    action: Action
    reason: Reason | None = None


class Ticket(BaseModel):
    id: int
    code: str
    title: str
    team: str
    priority: str
    status: State
    version: int
    citations: list[Citation]
    created: int


class Event(BaseModel):
    version: int
    action: str
    actor_role: str
    reason: str | None
    created: int
    sources: list[str]


ROUTES = {
    "IMP": "Support",
    "QA": "Qualitätssicherung",
    "OPS": "Betrieb",
    "DEV": "Entwicklung",
    "REL": "Produkt",
    "PM": "Produkt",
}
SPECIAL = {"IMP-410": "Produkt", "IMP-422": "Entwicklung", "IMP-460": "Betrieb"}
SEED = (
    "IMP-415",
    "OPS-503",
    "QA-101",
    "IMP-409",
    "DEV-301",
    "PM-501",
    "OPS-429",
    "REL-210",
    "IMP-422",
    "OPS-504",
)
# (allowed role, allowed previous states, target state)
RULES: dict[Action, tuple[Role, set[State], State]] = {
    "propose": ("support", {"open", "returned"}, "review"),
    "approve": ("qa", {"review"}, "approved"),
    "return": ("qa", {"review"}, "returned"),
    "close": ("ops", {"approved"}, "closed"),
}


def as_ticket(row: sqlite3.Row | None) -> Ticket:
    if row is None:
        raise RuleError(404, "Ticket nicht gefunden.")
    return Ticket(**dict(row), citations=json.loads(row["evidence"]))


def now() -> int:
    return int(time.time())


class Store:
    def __init__(self, path: Path, passages: list[Passage], seed: bool = True):
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.catalog = {p.code: p.section.split(" · ")[-1] for p in passages}
        with self.db() as conn:
            conn.executescript(Path(__file__).with_name("schema.sql").read_text(encoding="utf-8"))
        if seed:
            for n, code in enumerate(SEED, 1):
                if code in self.catalog:
                    self.create(Create(code=code, event_id=f"EVT-{n:08X}"), "support")

    @contextmanager
    def db(self, write: bool = False) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.path, timeout=6)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA foreign_keys = ON")
            if write:
                conn.execute("BEGIN IMMEDIATE")
            with conn:
                yield conn
        finally:
            conn.close()

    def create(self, payload: Create, role: Role) -> Ticket:
        if role != "support":
            raise RuleError(403, "Nur der Support kann Vorgänge anlegen.")
        code = payload.code
        if code not in self.catalog:
            raise RuleError(422, "Fehlercode ohne freigegebenes Handbuch.")
        priority = (
            "P1"
            if code in ("OPS-503", "OPS-507", "IMP-460")
            else "P3"
            if code.startswith(("PM", "QA", "REL"))
            else "P2"
        )
        team = SPECIAL.get(code, ROUTES.get(code.split("-")[0], "Support"))
        with self.db(True) as conn:
            prev = conn.execute(
                "SELECT * FROM tickets WHERE event_id=?", (payload.event_id,)
            ).fetchone()
            if prev:
                if prev["code"] != code:
                    raise RuleError(409, "Ereigniskennung wurde für einen anderen Fehler verwendet.")
                return as_ticket(prev)
            ts = now()
            cur = conn.execute(
                "INSERT INTO tickets(event_id,code,title,team,priority,created) VALUES(?,?,?,?,?,?)",
                (payload.event_id, code, self.catalog[code], team, priority, ts),
            )
            tid = cur.lastrowid
            conn.execute("INSERT INTO events VALUES(?,1,?,'create',NULL,'[]',?)", (tid, role, ts))
            return as_ticket(conn.execute("SELECT * FROM tickets WHERE id=?", (tid,)).fetchone())

    def tickets(self, state: State | None = None) -> list[Ticket]:
        with self.db() as conn:
            result = conn.execute(
                "SELECT * FROM tickets WHERE (? IS NULL OR status=?) ORDER BY id DESC", (state, state)
            )
            return [as_ticket(row) for row in result]

    def get(self, tid: int) -> Ticket:
        with self.db() as conn:
            return as_ticket(conn.execute("SELECT * FROM tickets WHERE id=?", (tid,)).fetchone())

    def history(self, tid: int) -> list[Event]:
        self.get(tid)
        with self.db() as conn:
            return [
                Event(**dict(row), sources=json.loads(row["evidence"]))
                for row in conn.execute(
                    "SELECT * FROM events WHERE ticket_id=? ORDER BY version", (tid,)
                )
            ]

    def change(
        self,
        tid: int,
        role: Role,
        req: Change,
        sources: dict[str, Passage],
        draft: Answer | None = None,
    ) -> Ticket:
        needed, allowed, target = RULES[req.action]
        if role != needed:
            raise RuleError(403, "Diese Rolle darf den Schritt nicht ausführen.")
        if (req.action == "return") != (req.reason is not None):
            raise RuleError(422, "Nur eine Rückgabe benötigt einen Grund.")
        with self.db(True) as conn:
            old = as_ticket(conn.execute("SELECT * FROM tickets WHERE id=?", (tid,)).fetchone())
            if old.version != req.version or old.status not in allowed:
                raise RuleError(409, "Dieser Stand ist nicht mehr bearbeitbar. Bitte neu laden.")
            citations = old.citations
            if req.action == "propose":
                if not draft or draft.status != "answered":
                    raise RuleError(409, "Kein belegter Vorschlag möglich.")
                citations = draft.citations
            if req.action != "return" and (
                not citations
                or any(
                    c.id not in sources
                    or sources[c.id].code != old.code
                    or not c.quote
                    or c.quote not in sources[c.id].text
                    for c in citations
                )
            ):
                raise RuleError(409, "Beleg fehlt oder ist veraltet. Erneute Prüfung erforderlich.")
            encoded = json.dumps([c.model_dump() for c in citations], ensure_ascii=False)
            cursor = conn.execute(
                "UPDATE tickets SET version=version+1,status=?,evidence=? WHERE id=? AND version=?",
                (target, encoded, tid, req.version),
            )
            if cursor.rowcount != 1:
                raise RuleError(409, "Gleichzeitige Änderung.")
            conn.execute(
                "INSERT INTO events VALUES(?,?,?,?,?,?,?)",
                (
                    tid,
                    req.version + 1,
                    role,
                    req.action,
                    req.reason,
                    json.dumps([c.id for c in citations]),
                    now(),
                ),
            )
            return as_ticket(conn.execute("SELECT * FROM tickets WHERE id=?", (tid,)).fetchone())

    def log(self, role: Role, answer: Answer) -> None:
        with self.db(True) as conn:
            conn.execute(
                "INSERT INTO traces VALUES(?,?,?,?,?,?,?)",
                (
                    answer.request_id,
                    role,
                    answer.status,
                    answer.latency_ms,
                    json.dumps([c.id for c in answer.citations]),
                    answer.mode,
                    now(),
                ),
            )

    def rate(self, role: Role, key: str, rating: Rating) -> None:
        with self.db(True) as conn:
            if not conn.execute("SELECT 1 FROM traces WHERE role=? AND id=?", (role, key)).fetchone():
                raise RuleError(404, "Anfrage nicht gefunden.")
            conn.execute(
                "INSERT INTO feedback VALUES(?,?) ON CONFLICT(trace_id) DO UPDATE SET rating=excluded.rating",
                (key, rating),
            )

    def purge(self, days: int = 14) -> int:
        if days < 1:
            raise ValueError("Choose at least one day.")
        with self.db(True) as conn:
            return conn.execute("DELETE FROM traces WHERE created<?", (now() - days * 86400,)).rowcount

    def summary(self) -> dict[str, Any]:
        with self.db() as conn:
            return {
                "states": dict(conn.execute("SELECT status,count(*) FROM tickets GROUP BY status")),
                "teams": dict(
                    conn.execute(
                        "SELECT team,count(*) FROM tickets WHERE status!='closed' GROUP BY team ORDER BY count(*) DESC,team"
                    )
                ),
                "codes": dict(
                    conn.execute(
                        "SELECT code,count(*) FROM tickets WHERE status!='closed' GROUP BY code ORDER BY count(*) DESC,code LIMIT 8"
                    )
                ),
                "requests": dict(conn.execute("SELECT status,count(*) FROM traces GROUP BY status")),
                "feedback": dict(conn.execute("SELECT rating,count(*) FROM feedback GROUP BY rating")),
                "mean_ms": conn.execute("SELECT round(avg(elapsed_ms),1) FROM traces").fetchone()[0],
                "returns": conn.execute("SELECT count(*) FROM events WHERE action='return'").fetchone()[
                    0
                ],
            }
