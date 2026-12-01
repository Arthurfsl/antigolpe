"""Consulta a reputação de links em serviços públicos, sem nunca acessar o link em si.

Só conversa com endereços fixos: Google Safe Browsing e RDAP (Registro.br / rdap.org).
"""

from __future__ import annotations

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


def analisar_reputacao(urls: list[str], consultas: Consultas) -> list[Sinal]:
    sinais: list[Sinal] = []
    perigosas = consultas.urls_perigosas(urls)
    for url in urls:
        if url in perigosas:
            sinais.append(Sinal(
                "rep.safe_browsing", "reputacao", Gravidade.ALTA,
                "Link possivelmente perigoso",
                "Este link aparece numa lista de sites suspeitos de golpe ou de vírus. "
                + _AVISO_GOOGLE,
                desarmar_url(url),
            ))

    vistos: set[str] = set()
    for url in urls:
        host = urlsplit(_com_esquema(url)).hostname or ""
        dominio = _TLD(host).top_domain_under_public_suffix
        if not dominio or dominio in vistos:
            continue
        vistos.add(dominio)
        dias = consultas.idade_dominio_dias(dominio)
        if dias is not None and dias < DIAS_DOMINIO_NOVO:
            sinais.append(Sinal(
                "rep.dominio_novo", "reputacao", Gravidade.MEDIA,
                "Site criado há poucos dias",
                f"Este site foi registrado há {dias} dia(s). Golpistas criam sites novos o tempo "
                "todo e os abandonam logo depois.",
                desarmar_url(dominio),
            ))
    return sinais
