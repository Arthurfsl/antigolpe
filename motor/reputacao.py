"""Consulta a reputação de links em serviços públicos, sem nunca acessar o link em si.

Só conversa com endereços fixos: Google Safe Browsing e RDAP (Registro.br / rdap.org).
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, wait
from datetime import UTC, datetime
from typing import Protocol
from urllib.parse import urlsplit

import httpx
import tldextract

from motor.sinais import Gravidade, Sinal, desarmar_url

_TLD = tldextract.TLDExtract(suffix_list_urls=())
_SAFE_BROWSING = "https://safebrowsing.googleapis.com/v4/threatMatches:find"
_AVISO_GOOGLE = (
    "Aviso fornecido pelo Google Safe Browsing "
    "(developers.google.com/safe-browsing/v4/advisory). Nenhuma lista é perfeita."
)
DIAS_DOMINIO_NOVO = 30
# Tempo máximo, somando todas as consultas, antes de responder sem esses sinais.
PRAZO_TOTAL_SEGUNDOS = 4.0


class Consultas(Protocol):
    def urls_perigosas(self, urls: list[str]) -> set[str]: ...

    def idade_dominio_dias(self, dominio: str) -> int | None: ...


class ConsultasVazias:
    """Não consulta nada. Usada em testes, no corpus e quando não há rede."""

    def urls_perigosas(self, urls: list[str]) -> set[str]:
        return set()

    def idade_dominio_dias(self, dominio: str) -> int | None:
        return None


def _com_esquema(url: str) -> str:
    return url if "://" in url else "http://" + url


class ConsultasHttp:
    def __init__(self, chave_safe_browsing: str | None, cliente: httpx.Client | None = None,
                 timeout: float = 3.0) -> None:
        self._chave = chave_safe_browsing
        self._cliente = cliente or httpx.Client(timeout=timeout)

    def urls_perigosas(self, urls: list[str]) -> set[str]:
        if not self._chave or not urls:
            return set()
        por_url = {_com_esquema(u): u for u in urls}
        corpo = {
            "client": {"clientId": "anti-golpe", "clientVersion": "1.0"},
            "threatInfo": {
                "threatTypes": ["MALWARE", "SOCIAL_ENGINEERING", "UNWANTED_SOFTWARE",
                                "POTENTIALLY_HARMFUL_APPLICATION"],
                "platformTypes": ["ANY_PLATFORM"],
                "threatEntryTypes": ["URL"],
                "threatEntries": [{"url": u} for u in por_url],
            },
        }
        try:
            r = self._cliente.post(_SAFE_BROWSING, params={"key": self._chave}, json=corpo)
            if r.status_code != 200:
                return set()
            achadas = {m["threat"]["url"] for m in r.json().get("matches", [])}
        except (httpx.HTTPError, ValueError, KeyError, TypeError):
            return set()
        return {original for enviada, original in por_url.items() if enviada in achadas}

    def idade_dominio_dias(self, dominio: str) -> int | None:
        if dominio.endswith(".br"):
            url = f"https://rdap.registro.br/domain/{dominio}"
        else:
            url = f"https://rdap.org/domain/{dominio}"
        try:
            r = self._cliente.get(url, follow_redirects=False)
            # rdap.org redireciona para o servidor oficial do registro; só seguimos se for https.
            for _ in range(3):
                if not r.is_redirect:
                    break
                destino = r.headers.get("location", "")
                if urlsplit(destino).scheme != "https":
                    return None
                r = self._cliente.get(destino, follow_redirects=False)
            if r.status_code != 200:
                return None
            for evento in r.json().get("events", []):
                if evento.get("eventAction") == "registration":
                    data = datetime.fromisoformat(evento["eventDate"].replace("Z", "+00:00"))
                    return (datetime.now(UTC) - data).days
        except (httpx.HTTPError, ValueError, KeyError, TypeError):
            return None
        return None


def _dominio(url: str) -> str:
    try:
        host = urlsplit(_com_esquema(url).replace("\\", "/")).hostname or ""
    except ValueError:
        return ""
    return _TLD(host).top_domain_under_public_suffix if host.isascii() else ""


def analisar_reputacao(urls: list[str], consultas: Consultas,
                       prazo: float = PRAZO_TOTAL_SEGUNDOS) -> list[Sinal]:
    """Consulta tudo em paralelo; o que não responder dentro do prazo é ignorado."""
    dominios = list(dict.fromkeys(d for d in map(_dominio, urls) if d))
    executor = ThreadPoolExecutor(max_workers=1 + len(dominios))
    try:
        f_perigosas = executor.submit(consultas.urls_perigosas, urls)
        f_idades = {d: executor.submit(consultas.idade_dominio_dias, d) for d in dominios}
        wait([f_perigosas, *f_idades.values()], timeout=prazo)
    finally:
        executor.shutdown(wait=False, cancel_futures=True)

    def resultado(futuro, padrao):
        if futuro.done() and not futuro.cancelled() and futuro.exception() is None:
            return futuro.result()
        return padrao

    sinais: list[Sinal] = []
    perigosas = resultado(f_perigosas, set())
    for url in urls:
        if url in perigosas:
            sinais.append(Sinal(
                "rep.safe_browsing", "reputacao", Gravidade.ALTA,
                "Link possivelmente perigoso",
                "Este link aparece numa lista de sites suspeitos de golpe ou de vírus. "
                + _AVISO_GOOGLE,
                desarmar_url(url),
            ))

    for dominio, futuro in f_idades.items():
        dias = resultado(futuro, None)
        if dias is not None and dias < DIAS_DOMINIO_NOVO:
            sinais.append(Sinal(
                "rep.dominio_novo", "reputacao", Gravidade.MEDIA,
                "Site criado há poucos dias",
                f"Este site foi registrado há {dias} dia(s). Golpistas criam sites novos o tempo "
                "todo e os abandonam logo depois.",
                desarmar_url(dominio),
            ))
    return sinais
