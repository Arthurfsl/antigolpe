"""Transforma a lista de sinais num nível de risco e em passos do que fazer."""

from __future__ import annotations

from motor.sinais import BRCode, Gravidade, NivelRisco, Resultado, Sinal

PASSOS: dict[NivelRisco, list[str]] = {
    NivelRisco.ALTO: [
        "Não clique no link e não faça nenhum pagamento.",
        "Se diz ser de um banco ou empresa, ligue para o número oficial que está no cartão "
        "ou no site.",
        "Apague a mensagem e bloqueie o contato.",
    ],
    NivelRisco.ATENCAO: [
        "Não tenha pressa: golpistas querem que você aja rápido.",
        "Confirme a história por outro meio, como uma ligação para a pessoa ou empresa.",
        "Na dúvida, peça ajuda a alguém de confiança antes de pagar.",
    ],
    NivelRisco.NENHUM: [
        "Não encontramos sinais de golpe, mas isso não garante que seja seguro.",
        "Se envolver dinheiro, confirme com a pessoa ou empresa por outro meio.",
    ],
}

_ORDEM = {Gravidade.ALTA: 0, Gravidade.MEDIA: 1, Gravidade.BAIXA: 2}


def classificar(sinais: list[Sinal], pix: list[BRCode]) -> Resultado:
    unicos: dict[tuple[str, str], Sinal] = {}
    for s in sinais:
        unicos.setdefault((s.id, s.evidencia), s)
    ordenados = sorted(unicos.values(), key=lambda s: _ORDEM[s.gravidade])

    medias = sum(s.gravidade == Gravidade.MEDIA for s in ordenados)
    if any(s.gravidade == Gravidade.ALTA for s in ordenados) or medias >= 2:
        nivel = NivelRisco.ALTO
    elif ordenados:
        nivel = NivelRisco.ATENCAO
    else:
        nivel = NivelRisco.NENHUM
    return Resultado(nivel=nivel, sinais=ordenados, passos=list(PASSOS[nivel]), pix=list(pix))
