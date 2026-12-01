"""Análise do texto da mensagem: regras por tipologia de golpe brasileira."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from functools import cache
from importlib import resources

import yaml

from motor.sinais import Gravidade, Sinal


def normalizar(texto: str) -> str:
    """Minúsculas, sem acentos e com espaços colapsados, para comparar termos."""
    decomposto = unicodedata.normalize("NFKD", texto)
    sem_acento = "".join(c for c in decomposto if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", sem_acento.casefold()).strip()


@dataclass(frozen=True)
class _Regra:
    id: str
    gravidade: Gravidade
    titulo: str
    explicacao: str
    grupos: tuple[tuple[tuple[str, re.Pattern[str]], ...], ...]
    exceto: tuple[re.Pattern[str], ...] = ()


@cache
def _regras() -> tuple[_Regra, ...]:
    bruto = resources.files("motor").joinpath("regras/tipologias.yaml").read_text("utf-8")
    regras = []
    for item in yaml.safe_load(bruto):
        grupos = tuple(
            tuple((termo, re.compile(rf"\b{re.escape(termo)}\b")) for termo in grupo)
            for grupo in item["todos"]
        )
        exceto = tuple(re.compile(rf"\b{re.escape(t)}\b") for t in item.get("exceto", []))
        regras.append(_Regra(item["id"], Gravidade(item["gravidade"]), item["titulo"],
                             item["explicacao"], grupos, exceto))
    return tuple(regras)


def analisar_texto(texto: str) -> list[Sinal]:
    t = normalizar(texto)
    sinais: list[Sinal] = []
    for regra in _regras():
        achados = [next((termo for termo, p in grupo if p.search(t)), None)
                   for grupo in regra.grupos]
        if all(achados) and not any(p.search(t) for p in regra.exceto):
            sinais.append(Sinal(regra.id, "texto", regra.gravidade, regra.titulo,
                                regra.explicacao, achados[-1]))
    return sinais
