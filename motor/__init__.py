"""Motor de análise de golpes: recebe um texto e devolve um Resultado explicado."""

from __future__ import annotations

import logging

from motor.extrator import extrair
from motor.pix import analisar_pix, decodificar_brcode
from motor.pontuacao import classificar
from motor.reputacao import Consultas, ConsultasVazias, analisar_reputacao
from motor.sinais import BRCode, Resultado, Sinal
from motor.texto import analisar_texto
from motor.url_estrutura import analisar_url, carregar_marcas

__all__ = ["analisar", "Resultado", "Sinal"]


def analisar(texto: str, consultas: Consultas | None = None) -> Resultado:
    consultas = consultas or ConsultasVazias()
    marcas = carregar_marcas()
    nomes_marcas = [m.nome for m in marcas]
    extraido = extrair(texto)

    sinais: list[Sinal] = analisar_texto(texto)
    for url in extraido.urls:
        sinais += analisar_url(url, marcas)

    pix: list[BRCode] = []
    for codigo in extraido.pix:
        sinais += analisar_pix(codigo, texto, nomes_marcas)
        try:
            br = decodificar_brcode(codigo)
        except ValueError:
            continue
        if br.crc_valido:  # dados de um código adulterado não merecem ser exibidos
            pix.append(br)

    try:
        sinais += analisar_reputacao(extraido.urls, consultas)
    except Exception:  # noqa: BLE001 — serviço externo fora do ar não pode derrubar a análise
        logging.getLogger("anti_golpe").warning("consulta de reputacao falhou; sinais omitidos")
    return classificar(sinais, pix)
