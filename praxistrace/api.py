"""HTTP boundary. Request bodies never appear in validation errors or access logs."""

from pathlib import Path
from typing import Annotated, Any

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from praxistrace import __version__
from praxistrace.auth import Gate
from praxistrace.config import Config, Role, RuleError
from praxistrace.fhir import Outcome, inspect_resource
from praxistrace.rag.generate import Answer
from praxistrace.rag.ingest import Passage
from praxistrace.rag.retrieve import Hit, Question
from praxistrace.service import Workspace
from praxistrace.store import Change, Create, Event, Rating, State, Ticket

WEB = Path(__file__).with_name("web")


class Vote(BaseModel):
    rating: Rating


def create_app(cfg: Config | None = None) -> FastAPI:
    cfg = cfg or Config.from_env()
    gate = Gate(cfg)
    service = Workspace(cfg)
    store = service.store
    demo = cfg.mode == "demo"
    app = FastAPI(
        title="PraxisTrace AI",
        version=__version__,
        docs_url=None,
        redoc_url=None,
        openapi_url="/openapi.json" if demo else None,
        description="Synthetic technical support. Demo selects X-Demo-Role. Protected mode expects a role bearer token.",
    )
    app.state.workspace = service
    Actor = Annotated[Role, Depends(gate.resolve)]

    @app.middleware("http")
    async def boundaries(request: Request, call_next: Any) -> Response:
        if request.method == "POST":
            if request.headers.get("content-type", "").split(";")[0] != "application/json":
                return JSONResponse(status_code=415, content={"detail": "JSON erforderlich."})
            size = request.headers.get("content-length", "")
            if (
                not size.isdigit()
                or len(size) > 6
                or int(size) > 32768
                or "transfer-encoding" in request.headers
            ):
                return JSONResponse(
                    status_code=413, content={"detail": "Maximal 32 KiB mit bekannter Länge."}
                )
            if request.headers.get("sec-fetch-site") == "cross-site":
                return JSONResponse(status_code=403, content={"detail": "Fremder Ursprung."})
        result = await call_next(request)
        result.headers["Cache-Control"] = "no-store"
        result.headers["X-Content-Type-Options"] = "nosniff"
        result.headers["Content-Security-Policy"] = (
            "default-src 'self'; style-src 'self'; script-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
        )
        result.headers["Referrer-Policy"] = "no-referrer"
        return result

    @app.exception_handler(RuleError)
    async def rejected(request: Request, exc: RuleError) -> JSONResponse:
        return JSONResponse(status_code=exc.status, content={"detail": exc.detail})

    @app.exception_handler(RequestValidationError)
    async def bad_input(request: Request, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=422, content={"detail": "Ungültige Eingabe. Eingabeformat und Länge prüfen."}
        )

    @app.get("/healthz", tags=["System"])
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/v1/info", tags=["System"])
    def info(role: Actor) -> dict[str, Any]:
        return dict(
            role=role,
            mode=cfg.mode,
            encoder=cfg.encoder,
            generator=cfg.generator,
            backend=cfg.backend,
            chunking=cfg.chunking,
            documents=len({p.document for p in service.search.passages}),
            passages=len(service.search.passages),
            codes=store.catalog,
        )

    @app.post("/v1/search", tags=["Knowledge"])
    def search(query: Question, role: Actor) -> list[Hit]:
        try:
            return service.search.find(query)
        except RuntimeError as err:
            raise RuleError(503, "Suchdienst nicht verfügbar.") from err

    @app.post("/v1/ask", tags=["Knowledge"])
    def ask(query: Question, role: Actor) -> Answer:
        return service.ask(query, role)

    @app.get("/v1/sources/{source_id}", tags=["Knowledge"])
    def source(source_id: str, role: Actor) -> Passage:
        if source_id not in service.search.by_id:
            raise RuleError(404, "Quelle nicht vorhanden.")
        return service.search.by_id[source_id]

    @app.post("/v1/feedback/{request_id}", tags=["Knowledge"])
    def feedback(request_id: str, vote: Vote, role: Actor) -> dict[str, bool]:
        store.rate(role, request_id, vote.rating)
        return {"saved": True}

    @app.post("/v1/inspect", tags=["FHIR"])
    def preflight(resource: dict[str, Any], role: Actor) -> Outcome:
        """Check a tiny synthetic FHIR R4 subset without writing the request."""
        return inspect_resource(resource)

    @app.get("/v1/tickets", tags=["Workflow"])
    def tickets(role: Actor, state: State | None = None) -> list[Ticket]:
        return store.tickets(state)

    @app.post("/v1/tickets", tags=["Workflow"])
    def create(body: Create, role: Actor) -> Ticket:
        return store.create(body, role)

    @app.get("/v1/tickets/{tid}", tags=["Workflow"])
    def ticket(tid: int, role: Actor) -> Ticket:
        return store.get(tid)

    @app.post("/v1/tickets/{tid}/transition", tags=["Workflow"])
    def change(tid: int, body: Change, role: Actor) -> Ticket:
        """Submit a sourced proposal, approve, return for revision or close."""
        return service.change(tid, role, body)

    @app.get("/v1/tickets/{tid}/events", tags=["Workflow"])
    def events(tid: int, role: Actor) -> list[Event]:
        return store.history(tid)

    @app.get("/v1/summary", tags=["Metrics"])
    def summary(role: Actor) -> dict[str, Any]:
        return store.summary()

    if demo:
        app.mount("/assets", StaticFiles(directory=WEB), name="assets")

        @app.get("/", include_in_schema=False)
        def index() -> FileResponse:
            return FileResponse(WEB / "index.html")

    return app
