"""Aplicação web: valida a entrada, chama o motor e devolve HTML ou JSON."""

from __future__ import annotations

import logging
import os
import time
from dataclasses import asdict
from pathlib import Path

from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from motor import analisar
from motor.reputacao import Consultas, ConsultasHttp

LIMITE_CARACTERES = 5000
LIMITE_POR_MINUTO = "20/minute"
MSG_VAZIO = "Cole uma mensagem para verificar."
MSG_LONGA = "Mensagem muito longa: cole até 5.000 caracteres."
MSG_LIMITE = "Muitas verificações em pouco tempo. Espere um minuto e tente de novo."

CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
    "frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
)

_PASTA = Path(__file__).parent
log = logging.getLogger("anti_golpe")

# As bibliotecas HTTP registram a URL de cada requisição (com a chave da API e o domínio que o
# usuário colou). Nada disso pode ir para o log.
for _nome in ("httpx", "httpcore"):
    logging.getLogger(_nome).setLevel(logging.WARNING)


class Pedido(BaseModel):
    conteudo: str


def _validar(conteudo: str) -> tuple[int, str] | None:
    if not conteudo.strip():
        return 400, MSG_VAZIO
    if len(conteudo) > LIMITE_CARACTERES:
        return 413, MSG_LONGA
    return None


def create_app(consultas: Consultas | None = None) -> FastAPI:
    consultas = consultas or ConsultasHttp(os.getenv("SAFE_BROWSING_API_KEY"))
    limiter = Limiter(key_func=get_remote_address)
    app = FastAPI(title="Anti-Golpe", docs_url="/api/docs", redoc_url=None)
    app.state.limiter = limiter
    templates = Jinja2Templates(directory=_PASTA / "templates")
    app.mount("/static", StaticFiles(directory=_PASTA / "static"), name="static")

    @app.exception_handler(RateLimitExceeded)
    async def _limite(request: Request, exc: RateLimitExceeded):
        if request.url.path.startswith("/api/"):
            return JSONResponse({"erro": MSG_LIMITE}, status_code=429)
        return templates.TemplateResponse(request, "inicio.html", {"erro": MSG_LIMITE},
                                          status_code=429)

    @app.middleware("http")
    async def _cabecalhos_e_log(request: Request, call_next):
        inicio = time.perf_counter()
        resposta = await call_next(request)
        resposta.headers["Content-Security-Policy"] = CSP
        resposta.headers["X-Content-Type-Options"] = "nosniff"
        resposta.headers["Referrer-Policy"] = "no-referrer"
        # Só metadados: nunca o conteúdo enviado.
        log.info("%s %s %s %.0fms", request.method, request.url.path, resposta.status_code,
                 (time.perf_counter() - inicio) * 1000)
        return resposta

    @app.get("/", response_class=HTMLResponse)
    async def inicio(request: Request):
        return templates.TemplateResponse(request, "inicio.html", {})

    @app.post("/analisar", response_class=HTMLResponse)
    @limiter.limit(LIMITE_POR_MINUTO)
    def analisar_form(request: Request, conteudo: str = Form("")):
        erro = _validar(conteudo)
        if erro:
            return templates.TemplateResponse(
                request, "inicio.html", {"erro": erro[1], "conteudo": conteudo[:LIMITE_CARACTERES]},
                status_code=erro[0])
        return templates.TemplateResponse(request, "resultado.html",
                                          {"r": analisar(conteudo, consultas)})

    @app.post("/api/analisar")
    @limiter.limit(LIMITE_POR_MINUTO)
    def analisar_api(request: Request, pedido: Pedido):
        erro = _validar(pedido.conteudo)
        if erro:
            return JSONResponse({"erro": erro[1]}, status_code=erro[0])
        r = analisar(pedido.conteudo, consultas)
        return {
            "nivel": r.nivel.value,
            "sinais": [asdict(s) for s in r.sinais],
            "passos": r.passos,
            "pix": [asdict(p) for p in r.pix],
        }

    return app


app = create_app()
