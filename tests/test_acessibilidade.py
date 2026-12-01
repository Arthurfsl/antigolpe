"""Roda com: pytest -m acessibilidade (precisa do Chromium do Playwright)."""

import os
import socket
import threading
import time

import pytest
import uvicorn

from app.main import create_app
from motor.reputacao import ConsultasVazias

pytestmark = pytest.mark.acessibilidade


@pytest.fixture(scope="module")
def servidor_vivo():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        porta = s.getsockname()[1]
    config = uvicorn.Config(create_app(ConsultasVazias()), host="127.0.0.1", port=porta,
                            log_level="warning")
    servidor = uvicorn.Server(config)
    threading.Thread(target=servidor.run, daemon=True).start()
    while not servidor.started:
        time.sleep(0.05)
    yield f"http://127.0.0.1:{porta}"
    servidor.should_exit = True


@pytest.fixture(scope="module")
def page():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        # Sem o Chromium do Playwright, use um Chrome local: CHROME_PATH=/usr/bin/google-chrome
        navegador = p.chromium.launch(executable_path=os.getenv("CHROME_PATH") or None)
        yield navegador.new_page(viewport={"width": 390, "height": 844})
        navegador.close()


def checar_axe(page):
    from axe_playwright_python.sync_playwright import Axe
    violacoes = Axe().run(page).response["violations"]
    graves = [v["id"] for v in violacoes if v["impact"] in ("serious", "critical")]
    assert graves == [], graves


def test_axe_sem_violacoes_graves(servidor_vivo, page):
    page.goto(servidor_vivo + "/")
    checar_axe(page)
    page.fill("textarea", "troquei de numero, me faz um pix")
    page.click("text=Verificar")
    page.wait_for_selector("[data-nivel]")
    checar_axe(page)
