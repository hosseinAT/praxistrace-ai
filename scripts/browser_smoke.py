"""Run a real local browser against a new disposable SQLite database."""

import os
import socket
import subprocess
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import ProxyHandler, build_opener

from playwright.sync_api import sync_playwright


def run() -> None:
    with TemporaryDirectory() as work:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        url = f"http://127.0.0.1:{port}/"
        env = {k: v for k, v in os.environ.items() if not k.startswith("PT_")}
        env["PT_DB"] = str(Path(work) / "temporary.db")
        proc = subprocess.Popen(
            [sys.executable, "-m", "praxistrace", "serve", "--port", str(port)], env=env
        )
        try:
            http = build_opener(ProxyHandler({}))
            for _ in range(100):
                try:
                    with http.open(url + "healthz", timeout=1) as resp:
                        assert resp.status == 200
                    break
                except OSError:
                    time.sleep(0.15)
            else:
                raise RuntimeError("API did not start.")
            with sync_playwright() as pw:
                browser = pw.chromium.launch(headless=True, executable_path=os.getenv("BROWSER_BIN"))
                page = browser.new_page(viewport={"width": 1344, "height": 920}, locale="de-DE")
                errors = []
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.set_default_timeout(10000)
                page.goto(url)

                def click(text: str) -> None:
                    page.get_by_role("button", name=text, exact=True).click()

                def nav(text: str) -> None:
                    page.get_by_role("link", name=text, exact=True).click()

                def check(text: str) -> None:
                    page.get_by_text(text, exact=False).first.wait_for()

                def width() -> None:
                    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")

                check("Passende Anleitung finden")
                width()
                click("Vorschlag zur Prüfung erstellen")
                check("Zur Demorolle QA wechseln")
                if os.getenv("PT_REVIEW_DIR"):
                    page.screenshot(
                        path=str(Path(os.environ["PT_REVIEW_DIR"]) / "review.png"), full_page=True
                    )
                click("Dokumenteneingang · S. 1 ↗")
                page.locator("#excerpt").get_by_text("application/pdf", exact=False).wait_for()
                click("Schließen")
                click("Zur Demorolle QA wechseln")
                click("Zurückgeben")
                click("Zur Demorolle Support wechseln")
                click("Vorschlag zur Prüfung erstellen")
                click("Zur Demorolle QA wechseln")
                click("Freigeben")
                click("Zur Demorolle Betrieb wechseln")
                click("Vorgang abschließen")
                check("Abgeschlossen · Kein externer Versand")
                page.locator("#role").select_option("support")
                nav("Wissenssuche")
                click("Antwort suchen")
                check("Antwort mit Belegen")
                click("Hilfreich")
                check("Bewertung gespeichert")
                click("Was bedeutet IMP-999?")
                check("Keine belastbare Antwort")
                nav("FHIR-Prüfung")
                click("Vorprüfung starten")
                click("Vorgang anlegen")
                check("Vorgang #11")
                nav("FHIR-Prüfung")
                page.locator("#sample").select_option("valid")
                click("Vorprüfung starten")
                check("Lokale Vorprüfung bestanden.")
                nav("Auswertung")
                check("QA-Rückgaben")
                page.set_viewport_size({"width": 390, "height": 844})
                for label in ["Auswertung", "Vorgänge", "Wissenssuche", "FHIR-Prüfung"]:
                    nav(label)
                    page.locator("h1").get_by_text(label, exact=True).wait_for()
                    width()
                assert not errors, errors
                print("Browser workflow passed:", browser.version)
                browser.close()
        finally:
            proc.terminate()
            proc.wait(timeout=12)


if __name__ == "__main__":
    run()
