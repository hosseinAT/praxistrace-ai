"""Optional, explicit upload of an unmodified distribution to a NEW GitHub repository."""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
NAME = "praxistrace-ai"
INDEX = "release-files.json"


def copy_distribution(destination: Path) -> int:
    manifest = json.loads((ROOT / INDEX).read_text(encoding="utf-8"))
    if not manifest or "README.md" not in manifest:
        raise RuntimeError("Invalid distribution.")
    for filename, digest in manifest.items():
        original = ROOT / filename
        if (
            not original.resolve().is_relative_to(ROOT)
            or original.is_symlink()
            or ".." in Path(filename).parts
            or Path(filename).is_absolute()
            or ".git" in Path(filename).parts
        ):
            raise RuntimeError("Unexpected path in distribution.")
        if hashlib.sha256(original.read_bytes()).hexdigest() != digest:
            raise RuntimeError(
                "File changed. Use the original ZIP or manually review your Git changes: " + filename
            )
        target = destination / filename
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(original, target)
    shutil.copy2(ROOT / INDEX, destination / INDEX)
    return len(manifest) + 1


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--public",
        action="store_true",
        help="Publish the original release under the active GitHub account.",
    )
    args = parser.parse_args()
    with TemporaryDirectory() as work:
        repo = Path(work) / NAME
        repo.mkdir()
        n = copy_distribution(repo)
        print("Verified files:", n)
        if not args.public:
            print("Local verification only. Use --public to create the public repository.")
            return
        if not shutil.which("git") or not shutil.which("gh"):
            raise SystemExit("Install Git and GitHub CLI first.")
        env = {
            k: v for k, v in os.environ.items() if not k.startswith(("GIT_AUTHOR_", "GIT_COMMITTER_"))
        }
        env["GH_HOST"] = "github.com"
        env["GIT_CONFIG_NOSYSTEM"] = "1"

        def run(*cmd: str) -> None:
            subprocess.run(cmd, cwd=repo, env=env, check=True)

        if subprocess.run(
            ["gh", "auth", "status", "-h", "github.com"],
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        ).returncode:
            run(
                "gh",
                "auth",
                "login",
                "-h",
                "github.com",
                "--web",
                "--git-protocol",
                "https",
                "--scopes",
                "workflow",
            )
        login = subprocess.check_output(
            ["gh", "api", "user", "--jq", ".login"], text=True, env=env
        ).strip()
        target = f"{login}/{NAME}"
        if (
            input(f"Publish https://github.com/{target} publicly? Type YES to continue: ").strip()
            != "YES"
        ):
            return
        run("git", "init", "-b", "main")
        run("git", "config", "user.name", "PraxisTrace AI")
        run("git", "config", "user.email", "project@praxistrace.invalid")
        run("git", "config", "commit.gpgsign", "false")
        run("git", "config", "core.autocrlf", "false")
        run("git", "add", "--force", ".")
        run(
            "git", "commit", "-m", "Add synthetic document support, evidence retrieval and human review"
        )
        run(
            "gh",
            "repo",
            "create",
            target,
            "--public",
            "--description",
            "Local-first FHIR document support with grounded RAG, MCP and a QA workflow",
            "--source=.",
            "--remote=origin",
        )
        run(
            "git",
            "-c",
            "credential.helper=",
            "-c",
            "credential.helper=!gh auth git-credential",
            "push",
            "-u",
            "origin",
            "main",
        )
        run("gh", "repo", "view", target, "--json", "url", "--jq", ".url")


if __name__ == "__main__":
    main()
