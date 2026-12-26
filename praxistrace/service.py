"""Application services shared by HTTP, CLI and the read-only MCP facade."""

from time import perf_counter

from praxistrace.config import Config, Role, RuleError
from praxistrace.rag.generate import Answer, Assistant
from praxistrace.rag.retrieve import Question, Search
from praxistrace.store import Change, Store, Ticket


class Workspace:
    def __init__(self, cfg: Config):
        self.cfg = cfg
        self.search = Search(cfg)
        self.assistant = Assistant(cfg, self.search)
        self.store = Store(cfg.db, self.search.passages, seed=cfg.mode == "demo")

    def ask(self, question: Question, role: Role) -> Answer:
        start = perf_counter()
        try:
            answer = self.assistant.ask(question)
        except RuntimeError as err:
            raise RuleError(503, "Suche vorübergehend nicht verfügbar.") from err
        answer.latency_ms = round((perf_counter() - start) * 1000, 2)
        self.store.log(role, answer)
        return answer

    def change(self, tid: int, role: Role, req: Change) -> Ticket:
        draft = None
        if req.action == "propose":
            if role != "support":
                raise RuleError(403, "Nur der Support kann Vorschläge einreichen.")
            ticket = self.store.get(tid)
            if ticket.version != req.version or ticket.status not in {"open", "returned"}:
                raise RuleError(409, "Vorgang wurde bereits geändert.")
            draft = self.ask(Question(text=f"Was tun bei {ticket.code}?"), role)
        return self.store.change(tid, role, req, self.search.by_id, draft)
