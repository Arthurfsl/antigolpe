"""Modelos de dados compartilhados pelo motor de análise."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import StrEnum


class Gravidade(StrEnum):
    ALTA = "alta"
    MEDIA = "media"
    BAIXA = "baixa"


@dataclass(frozen=True)
class Sinal:
    """Um indício de golpe encontrado por algum analisador."""

    id: str
    categoria: str
    gravidade: Gravidade
    titulo: str
    explicacao: str
    evidencia: str = ""


class NivelRisco(StrEnum):
    ALTO = "Alto risco"
    ATENCAO = "Atenção"
    NENHUM = "Nenhum sinal encontrado"


@dataclass(frozen=True)
class BRCode:
    """Campos lidos de um Pix Copia e Cola. O nome é declarado por quem gerou o código."""

    chave: str | None
    valor: str | None
    nome: str | None
    cidade: str | None
    url_cobranca: str | None
    crc_valido: bool


@dataclass(frozen=True)
class Resultado:
    nivel: NivelRisco
    sinais: list[Sinal] = field(default_factory=list)
    passos: list[str] = field(default_factory=list)
    pix: list[BRCode] = field(default_factory=list)


_ESQUEMA = re.compile(r"^(https?)(://)", re.IGNORECASE)


def desarmar_url(url: str) -> str:
    """Deixa o link impossível de clicar: http→hxxp e pontos do host → [.]."""
    esquema = ""
    resto = url
    m = _ESQUEMA.match(url)
    if m:
        esquema = m.group(1).lower().replace("tt", "xx") + m.group(2)
        resto = url[m.end():]
    host, sep, caminho = resto.partition("/")
    return esquema + host.replace(".", "[.]") + sep + caminho
