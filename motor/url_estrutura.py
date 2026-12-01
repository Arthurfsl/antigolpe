"""Análise do endereço de um link, sem acessá-lo."""

from __future__ import annotations

import ipaddress
import re
import unicodedata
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
# "parecido", senão qualquer site de duas letras viraria alarme. Nomes de 4 a 5 letras
# (itau, inter) aceitam 1 letra trocada; a partir de 6 letras, até 2.
_TAMANHO_MINIMO_PARECIDO = 4


def _distancia_maxima(rotulo: str) -> int:
    return 1 if len(rotulo) <= 5 else 2


@dataclass(frozen=True)
class Marca:
    nome: str
    palavras: list[str]
    dominios: list[str]
    # Para palavras comuns (receita, caixa): só conta como parte separada do endereço,
    # assim "receitas.globo.com" ou "caixadesapato.com.br" não viram alarme.
    palavra_inteira: bool = False

    def citada_em(self, host: str) -> bool:
        for p in self.palavras:
            if self.palavra_inteira:
                if re.search(rf"(^|[.-]){re.escape(p)}($|[.-])", host):
                    return True
            elif p in host:
                return True
        return False


@cache
def _marcas_do_arquivo() -> tuple[Marca, ...]:
    texto = resources.files("motor").joinpath("regras/marcas.yaml").read_text(encoding="utf-8")
    return tuple(Marca(**item) for item in yaml.safe_load(texto))


def carregar_marcas() -> list[Marca]:
    return list(_marcas_do_arquivo())


def _sem_acento(texto: str) -> str:
    decomposto = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in decomposto if not unicodedata.combining(c))


def _host(url: str) -> str:
    """Host do jeito que o navegador lê: barra invertida vale como barra. Lança ValueError."""
    alvo = url if "://" in url else "http://" + url
    alvo = alvo.replace("\\", "/")
    return (urlsplit(alvo).hostname or "").rstrip(".").lower()


def _autoridade(url: str) -> str:
    resto = url.split("://", 1)[1] if "://" in url else url
    return re.split(r"[/?#]", resto, maxsplit=1)[0]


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
    evidencia = desarmar_url(url)
    sinais: list[Sinal] = []

    def sinal(id_: str, gravidade: Gravidade, titulo: str, explicacao: str) -> None:
        sinais.append(Sinal(id_, "url", gravidade, titulo, explicacao, evidencia))

    if url.lower().startswith("http://"):
        sinal("url.sem_https", Gravidade.BAIXA, "Link sem cadeado (sem https)",
              "Sites de bancos e lojas sérias sempre usam https. Este link não usa.")

    autoridade = _autoridade(url)
    if "\\" in autoridade or "@" in autoridade:
        sinal("url.disfarce", Gravidade.ALTA, "Link com truque para esconder o site verdadeiro",
              "O endereço usa um símbolo (@ ou \\) que faz o navegador ir para outro site, "
              "diferente do nome que aparece no começo do link. É um truque clássico de golpe.")

    try:
        host = _host(url)
        partes = _TLD(host) if host else None
    except ValueError:
        return [Sinal("url.malformado", "url", Gravidade.MEDIA, "Link com formato estranho",
                      "Este link tem caracteres que não deveriam estar num endereço. Pode ser uma "
                      "tentativa de enganar quem lê ou o próprio verificador.", evidencia)]

    if not host or not partes or _oficial(host, marcas):
        return sinais

    nao_ascii = not host.isascii()
    esqueleto = _sem_acento(host) if nao_ascii else host

    registravel = _TLD(esqueleto).top_domain_under_public_suffix if nao_ascii else \
        partes.top_domain_under_public_suffix

    if _eh_ip(host):
        sinal("url.ip", Gravidade.MEDIA, "Link com números no lugar do nome do site",
              "Sites verdadeiros usam um nome, como banco.com.br. Um endereço só com números "
              "é comum em golpes.")

    imitada = next((m for m in marcas if m.citada_em(esqueleto)), None)
    if nao_ascii and _oficial(esqueleto, marcas):
        oficial = next(m for m in marcas
                       if any(esqueleto == d or esqueleto.endswith("." + d) for d in m.dominios))
        sinal("url.parecido_oficial", Gravidade.ALTA, f"Endereço quase igual ao de {oficial.nome}",
              f"O endereço imita o site oficial de {oficial.nome} usando letras com acento ou "
              "de outro alfabeto. Parece igual, mas leva a outro lugar.")
    elif imitada:
        sinal("url.marca_imitada", Gravidade.ALTA, f"Link imita {imitada.nome}",
              f"O endereço usa o nome {imitada.nome}, mas não é um site oficial. "
              "Golpistas fazem isso para parecer confiáveis.")
    elif registravel:
        parecida = next(
            (m for m in marcas for d in m.dominios
             if len(d.split(".")[0]) >= _TAMANHO_MINIMO_PARECIDO
             and 0 < _levenshtein(registravel, d) <= _distancia_maxima(d.split(".")[0])),
            None,
        )
        if parecida:
            sinal("url.parecido_oficial", Gravidade.ALTA,
                  f"Endereço quase igual ao de {parecida.nome}",
                  f"O endereço é muito parecido com o site oficial de {parecida.nome}, mas com "
                  "letras trocadas. É um truque comum para enganar quem lê rápido.")

    if nao_ascii or any(rotulo.startswith("xn--") for rotulo in host.split(".")):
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
