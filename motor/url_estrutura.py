"""Análise do endereço de um link, sem acessá-lo."""

from __future__ import annotations

import ipaddress
from dataclasses import dataclass
from functools import cache
from importlib import resources
from urllib.parse import urlsplit

import tldextract
import yaml

from motor.sinais import Gravidade, Sinal, desarmar_url

_TLD = tldextract.TLDExtract(suffix_list_urls=())

ENCURTADORES = {
    "bit.ly", "tinyurl.com", "cutt.ly", "is.gd", "t.co", "rb.gy",
    "encurtador.com.br", "abre.ai", "short.gy", "tiny.cc",
}
TLDS_INCOMUNS = {
    "xyz", "top", "click", "online", "site", "icu", "buzz", "live", "info", "shop", "vip", "cc",
}
# Domínios oficiais com nome muito curto (ex.: bb.com.br) não entram na comparação de
# "parecido", senão qualquer site de duas letras viraria alarme.
_TAMANHO_MINIMO_PARECIDO = 5


@dataclass(frozen=True)
class Marca:
    nome: str
    palavras: list[str]
    dominios: list[str]


@cache
def _marcas_do_arquivo() -> tuple[Marca, ...]:
    texto = resources.files("motor").joinpath("regras/marcas.yaml").read_text(encoding="utf-8")
    return tuple(Marca(**item) for item in yaml.safe_load(texto))


def carregar_marcas() -> list[Marca]:
    return list(_marcas_do_arquivo())


def _host(url: str) -> str:
    alvo = url if "://" in url else "http://" + url
    return (urlsplit(alvo).hostname or "").rstrip(".").lower()


def _oficial(host: str, marcas: list[Marca]) -> bool:
    return any(host == d or host.endswith("." + d) for m in marcas for d in m.dominios)


def _levenshtein(a: str, b: str) -> int:
    anterior = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        atual = [i]
        for j, cb in enumerate(b, 1):
            atual.append(min(anterior[j] + 1, atual[j - 1] + 1, anterior[j - 1] + (ca != cb)))
        anterior = atual
    return anterior[-1]


def _eh_ip(host: str) -> bool:
    try:
        ipaddress.ip_address(host.strip("[]"))
        return True
    except ValueError:
        return False


def analisar_url(url: str, marcas: list[Marca]) -> list[Sinal]:
    host = _host(url)
    evidencia = desarmar_url(url)
    sinais: list[Sinal] = []

    def sinal(id_: str, gravidade: Gravidade, titulo: str, explicacao: str) -> None:
        sinais.append(Sinal(id_, "url", gravidade, titulo, explicacao, evidencia))

    if url.lower().startswith("http://"):
        sinal("url.sem_https", Gravidade.BAIXA, "Link sem cadeado (sem https)",
              "Sites de bancos e lojas sérias sempre usam https. Este link não usa.")

    if not host or _oficial(host, marcas):
        return sinais

    partes = _TLD(host)
    registravel = partes.top_domain_under_public_suffix

    if _eh_ip(host):
        sinal("url.ip", Gravidade.MEDIA, "Link com números no lugar do nome do site",
              "Sites verdadeiros usam um nome, como banco.com.br. Um endereço só com números "
              "é comum em golpes.")

    imitada = next((m for m in marcas if any(p in host for p in m.palavras)), None)
    if imitada:
        sinal("url.marca_imitada", Gravidade.ALTA, f"Link imita {imitada.nome}",
              f"O endereço usa o nome {imitada.nome}, mas não é um site oficial. "
              "Golpistas fazem isso para parecer confiáveis.")
    elif registravel:
        parecida = next(
            (m for m in marcas for d in m.dominios
             if len(d.split(".")[0]) >= _TAMANHO_MINIMO_PARECIDO
             and 0 < _levenshtein(registravel, d) <= 2),
            None,
        )
        if parecida:
            sinal("url.parecido_oficial", Gravidade.ALTA,
                  f"Endereço quase igual ao de {parecida.nome}",
                  f"O endereço é muito parecido com o site oficial de {parecida.nome}, mas com "
                  "letras trocadas. É um truque comum para enganar quem lê rápido.")

    if any(rotulo.startswith("xn--") for rotulo in host.split(".")):
        sinal("url.punycode", Gravidade.MEDIA, "Link com letras disfarçadas",
              "O endereço usa letras especiais que parecem normais, mas são outras. "
              "Isso costuma ser usado para imitar sites conhecidos.")

    if registravel in ENCURTADORES:
        sinal("url.encurtador", Gravidade.MEDIA, "Link encurtado esconde o destino",
              "Não dá para saber para qual site este link leva. Golpistas usam encurtadores "
              "para esconder sites falsos.")

    if partes.suffix in TLDS_INCOMUNS:
        sinal("url.tld_incomum", Gravidade.BAIXA, "Final de endereço pouco usado no Brasil",
              f"Sites terminados em .{partes.suffix} são baratos e muito usados em golpes. "
              "Bancos e lojas brasileiras costumam usar .com.br.")

    return sinais
