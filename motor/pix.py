"""Leitura do Pix Copia e Cola (BR Code, padrão EMV do Banco Central) e sinais de golpe."""

from __future__ import annotations

import re
from typing import Literal
from urllib.parse import urlsplit

from motor.sinais import BRCode, Gravidade, Sinal
from motor.texto import normalizar

_GUI_PIX = "br.gov.bcb.pix"
_PALAVRAS_EMPRESA = ("empresa", "banco", "governo", "receita", "loja")

_AVISO_NOME = (
    "O nome dentro do código é escrito por quem gerou o Pix e pode ser falso. "
    "Antes de confirmar, confira o nome que aparece no app do seu banco."
)


def crc16_ccitt(dados: str) -> str:
    """CRC-16/CCITT-FALSE (polinômio 0x1021, valor inicial 0xFFFF), em 4 dígitos hexadecimais."""
    crc = 0xFFFF
    for byte in dados.encode("utf-8"):
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) if crc & 0x8000 else (crc << 1)
            crc &= 0xFFFF
    return f"{crc:04X}"


def _ler_tlv(texto: str) -> dict[str, str]:
    """Lê uma sequência de campos TAG(2) + TAMANHO(2) + VALOR. Lança ValueError se malformada."""
    campos: dict[str, str] = {}
    i = 0
    while i < len(texto):
        tag, tamanho = texto[i : i + 2], texto[i + 2 : i + 4]
        if not (tag.isdigit() and tamanho.isdigit()):
            raise ValueError(f"campo inválido na posição {i}")
        fim = i + 4 + int(tamanho)
        if fim > len(texto):
            raise ValueError(f"campo {tag} maior que o código")
        campos[tag] = texto[i + 4 : fim]
        i = fim
    return campos


def decodificar_brcode(codigo: str) -> BRCode:
    campos = _ler_tlv(codigo)
    if "63" not in campos or not codigo.endswith(campos["63"]):
        raise ValueError("código sem CRC no final")
    conta = _ler_tlv(campos.get("26", ""))
    if conta.get("00", "").casefold() != _GUI_PIX:
        raise ValueError("não é um código Pix")
    return BRCode(
        chave=conta.get("01"),
        valor=campos.get("54"),
        nome=campos.get("59"),
        cidade=campos.get("60"),
        url_cobranca=conta.get("25"),
        crc_valido=crc16_ccitt(codigo[:-4]) == campos["63"].upper(),
    )


def tipo_chave(chave: str) -> Literal["cpf", "cnpj", "email", "telefone", "aleatoria"]:
    if re.fullmatch(r"\+\d{10,15}", chave):
        return "telefone"
    if "@" in chave:
        return "email"
    if re.fullmatch(r"\d{11}", chave):
        return "cpf"
    if re.fullmatch(r"\d{14}", chave):
        return "cnpj"
    return "aleatoria"


def _marcas_citadas(texto: str, nomes_marcas: list[str]) -> list[str]:
    t = normalizar(texto)
    return [m for m in nomes_marcas if re.search(rf"\b{re.escape(normalizar(m))}\b", t)]


def analisar_pix(codigo: str, texto: str, nomes_marcas: list[str]) -> list[Sinal]:
    try:
        br = decodificar_brcode(codigo)
    except ValueError:
        return [Sinal(
            "pix.malformado", "pix", Gravidade.ALTA,
            "Código Pix com defeito",
            "Este código Pix não está no formato oficial. Pode ter sido cortado ou montado à mão "
            "por um golpista. Não use este código.",
        )]
    if not br.crc_valido:
        return [Sinal(
            "pix.crc_invalido", "pix", Gravidade.ALTA,
            "Código Pix alterado",
            "A conferência interna do código não bate: ele foi alterado ou está incompleto. "
            "Não pague com este código.",
        )]

    sinais: list[Sinal] = []
    citadas = _marcas_citadas(texto, nomes_marcas)
    t = normalizar(texto)
    fala_de_empresa = bool(citadas) or any(re.search(rf"\b{p}\b", t) for p in _PALAVRAS_EMPRESA)

    if br.chave and tipo_chave(br.chave) == "cpf" and fala_de_empresa:
        sinais.append(Sinal(
            "pix.chave_cpf_empresa", "pix", Gravidade.ALTA,
            "Pagamento para pessoa física, não para empresa",
            "A mensagem fala em nome de uma empresa ou órgão, mas o Pix vai para o CPF de uma "
            "pessoa. Empresas de verdade recebem em conta da própria empresa. " + _AVISO_NOME,
            evidencia="chave do tipo CPF",
        ))

    nome = normalizar(br.nome or "")
    divergentes = [m for m in citadas if normalizar(m) not in nome]
    if divergentes:
        sinais.append(Sinal(
            "pix.nome_divergente", "pix", Gravidade.MEDIA,
            f"O nome no Pix não é {divergentes[0]}",
            f"A mensagem cita {divergentes[0]}, mas o código diz que o dinheiro vai para "
            f"\"{br.nome}\". " + _AVISO_NOME,
            evidencia=br.nome or "",
        ))

    if br.url_cobranca:
        try:
            host = urlsplit("https://" + br.url_cobranca.split("://")[-1]).hostname or ""
        except ValueError:
            host = br.url_cobranca[:60]
        sinais.append(Sinal(
            "pix.qr_dinamico", "pix", Gravidade.BAIXA,
            "Pix de cobrança gerado por sistema",
            "Este código busca os dados do pagamento num endereço da internet. Confira com calma "
            "o nome do recebedor no app do seu banco.",
            evidencia=host,
        ))
    return sinais
