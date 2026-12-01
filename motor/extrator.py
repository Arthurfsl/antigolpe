"""Encontra links e códigos Pix Copia e Cola dentro de um texto colado pelo usuário."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

import tldextract

MAX_LINKS = 10

# Lista de sufixos embutida no pacote: nenhuma consulta de rede.
_TLD = tldextract.TLDExtract(suffix_list_urls=())

_PIX = re.compile(r"000201.*?6304[0-9A-Fa-f]{4}", re.DOTALL)
_URL_COM_ESQUEMA = re.compile(r"https?://[^\s<>\"']+", re.IGNORECASE)
_URL_SEM_ESQUEMA = re.compile(
    r"(?<![\w@.-])((?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z][a-z0-9-]*[a-z0-9](?:/[^\s<>\"']*)?)",
    re.IGNORECASE,
)
_PONTUACAO_FINAL = ".,;:!?)]}'\""


@dataclass
class Extraido:
    urls: list[str] = field(default_factory=list)
    pix: list[str] = field(default_factory=list)


def _tem_sufixo_valido(candidato: str) -> bool:
    host = candidato.split("/", 1)[0]
    partes = _TLD(host)
    return bool(partes.domain and partes.suffix)


def extrair(texto: str) -> Extraido:
    pix = [re.sub(r"[\r\n]", "", m.group(0)) for m in _PIX.finditer(texto)]
    sem_pix = _PIX.sub(" ", texto)

    encontrados: list[tuple[int, str]] = []
    ocupado: list[tuple[int, int]] = []
    for m in _URL_COM_ESQUEMA.finditer(sem_pix):
        encontrados.append((m.start(), m.group(0).rstrip(_PONTUACAO_FINAL)))
        ocupado.append(m.span())
    for m in _URL_SEM_ESQUEMA.finditer(sem_pix):
        if any(a <= m.start() < b for a, b in ocupado):
            continue
        candidato = m.group(1).rstrip(_PONTUACAO_FINAL)
        if _tem_sufixo_valido(candidato):
            encontrados.append((m.start(), candidato))

    urls: list[str] = []
    for _, url in sorted(encontrados):
        if url not in urls:
            urls.append(url)
    return Extraido(urls=urls[:MAX_LINKS], pix=pix)
