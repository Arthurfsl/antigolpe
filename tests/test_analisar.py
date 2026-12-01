from conftest import PIX_OFICIAL

from motor import analisar
from motor.sinais import NivelRisco


def test_analisar_ponta_a_ponta_offline():
    r = analisar("Correios: sua encomenda tem uma taxa pendente. "
                 "Pague em correios-taxa.xyz/pagar hoje")
    assert r.nivel == NivelRisco.ALTO
    assert {"texto.falsa_taxa", "url.marca_imitada"} <= {s.id for s in r.sinais}


def test_analisar_inclui_pix_decodificado():
    assert analisar(PIX_OFICIAL).pix[0].nome == "Fulano de Tal"


def test_pix_invalido_nao_entra_na_lista_pix():
    # código real com uma letra apagada: os tamanhos dos campos deixam de bater
    r = analisar(PIX_OFICIAL.replace("Fulano de Tal", "Fulano de Ta"))
    assert r.pix == [] and r.nivel == NivelRisco.ALTO


def test_mensagem_comum():
    assert analisar("Oi filho, chego às 18h. Beijo").nivel == NivelRisco.NENHUM


def test_pix_adulterado_nao_mostra_dados():
    r = analisar(PIX_OFICIAL.replace("Fulano de Tal", "Fulano de Taa"))
    assert r.pix == [] and "pix.crc_invalido" in {s.id for s in r.sinais}
