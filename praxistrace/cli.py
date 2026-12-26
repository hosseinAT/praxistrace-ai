"""Command-line entry points. Run from the repository root."""

import argparse
import json
import sys
from pathlib import Path

from praxistrace.config import Config


def main() -> None:
    parser = argparse.ArgumentParser(prog="praxistrace")
    commands = parser.add_subparsers(dest="command", required=True)
    serve = commands.add_parser("serve")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", default=8040, type=int)
    commands.add_parser("mcp")
    commands.add_parser("triage").add_argument("ticket_id", type=int)
    commands.add_parser("openapi")
    commands.add_parser("purge").add_argument("--days", type=int, default=14)
    commands.add_parser("ask").add_argument("text")
    bench = commands.add_parser("evaluate")
    bench.add_argument("--matrix", action="store_true")
    bench.add_argument("--output", type=Path, default=Path("artifacts/evaluation.json"))
    args = parser.parse_args()
    cfg = Config.from_env()
    if args.command == "serve":
        import uvicorn

        from praxistrace.api import create_app

        uvicorn.run(create_app(cfg), host=args.host, port=args.port, access_log=False)
    elif args.command == "triage":
        from praxistrace.agent import run as triage

        triage(cfg, args.ticket_id)
    elif args.command == "mcp":
        from praxistrace.mcp_server import run

        run()
    elif args.command == "openapi":
        from tempfile import TemporaryDirectory

        from praxistrace.api import create_app

        with TemporaryDirectory() as path:
            print(
                json.dumps(
                    create_app(Config(db=Path(path) / "docs.db")).openapi(), indent=2, sort_keys=True
                )
            )
    elif args.command == "evaluate":
        from praxistrace.evaluation import evaluate

        result = evaluate(cfg, args.matrix)
        args.output.parent.mkdir(exist_ok=True, parents=True)
        args.output.write_text(
            json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        print(json.dumps(result["summary"], indent=2))
        if not result["passed"]:
            sys.exit(1)
    else:
        from praxistrace.rag.retrieve import Question
        from praxistrace.service import Workspace

        if cfg.mode != "demo":
            parser.error("Use an authenticated API in protected mode.")
        service = Workspace(cfg)
        if args.command == "purge":
            print(service.store.purge(args.days))
        else:
            print(service.ask(Question(text=args.text), "support").model_dump_json(indent=2))


if __name__ == "__main__":
    main()
