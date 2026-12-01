"""Encontra links e códigos Pix Copia e Cola dentro de um texto colado pelo usuário."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

import tldextract

MAX_LINKS = 10

# Lista de sufixos embutida no pacote: nenhuma consulta de rede.
_TLD = tldextract.TLDExtract(suffix_list_urls=())

_QUEBRA_DE_LINHA = re.compile(r"\r?\n[ \t]*")  # o WhatsApp quebra códigos longos em linhas
_PIX_APROXIMADO = re.compile(r"000201.*?6304[0-9A-Fa-f]{4}", re.DOTALL)
_TAMANHO_MAXIMO_PIX = 512
_URL_COM_ESQUEMA = re.compile(r"https?://[^\s<>\"']+", re.IGNORECASE)
# Rótulos com letras de qualquer alfabeto (para pegar "itaú-seguro.com" também).
_ROTULO = r"[^\W_](?:[\w-]*[^\W_])?"
_URL_SEM_ESQUEMA = re.compile(
    rf"(?<![\w@.-])((?:{_ROTULO}\.)+[^\W\d_](?:[\w-]*[^\W_])?(?:/[^\s<>\"']*)?)",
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


def _ler_pix(a_partir: str) -> str | None:
    """Percorre os campos TAG+TAMANHO+VALOR até o campo 63 (CRC). None se não for TLV."""
    i = 0
    while i + 4 <= min(len(a_partir), _TAMANHO_MAXIMO_PIX):
        tag, tamanho = a_partir[i : i + 2], a_partir[i + 2 : i + 4]
        if not (tag.isdigit() and tamanho.isdigit()):
            return None
        fim = i + 4 + int(tamanho)
        if fim > len(a_partir):
            return None
        if tag == "63":
            return a_partir[:fim] if tamanho == "04" else None
        i = fim
    return None


def _achar_pix(texto: str) -> tuple[list[str], list[tuple[int, int]]]:
    """Códigos Pix e os trechos do texto que eles ocupam.

    Primeiro tenta ler o código campo a campo (assim um "6304" dentro de uma chave não corta o
    código). Se não der, mas o trecho tiver cara de Pix, devolve o trecho aproximado para ser
    apontado como "código com defeito".
    """
    codigos: list[str] = []
    trechos: list[tuple[int, int]] = []
    for m in re.finditer("000201", texto):
        if any(a <= m.start() < b for a, b in trechos):
            continue
        resto = texto[m.start() : m.start() + 4 * _TAMANHO_MAXIMO_PIX]
        limpo = _QUEBRA_DE_LINHA.sub("", resto)
        codigo = _ler_pix(limpo)
        if codigo is None:
            aprox = _PIX_APROXIMADO.match(limpo)
            if not aprox or "br.gov.bcb.pix" not in aprox.group(0).casefold() \
                    or "000201" in aprox.group(0)[6:]:
                continue
            codigo = aprox.group(0)
        # Mapeia o fim do código limpo de volta para a posição no texto original.
        lidos, fim = 0, m.start()
        while lidos < len(codigo) and fim < len(texto):
            q = _QUEBRA_DE_LINHA.match(texto, fim)
            if q and q.end() > fim:
                fim = q.end()
                continue
            fim += 1
            lidos += 1
        codigos.append(codigo)
        trechos.append((m.start(), fim))
    return codigos, trechos


def extrair(texto: str) -> Extraido:
    pix, trechos = _achar_pix(texto)
    sem_pix = texto
    for a, b in reversed(trechos):
        sem_pix = sem_pix[:a] + " " * (b - a) + sem_pix[b:]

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
