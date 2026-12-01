from conftest import PIX_OFICIAL as PIX
from conftest import montar_pix

from motor.pix import analisar_pix, crc16_ccitt, decodificar_brcode, tipo_chave
from motor.texto import normalizar


def test_crc_exemplo_oficial_bc():
    assert crc16_ccitt(PIX[:-4]) == "1D3D"


def test_decodifica_exemplo_oficial():
    b = decodificar_brcode(PIX)
    assert (b.chave, b.nome, b.cidade, b.valor, b.crc_valido) == (
        "123e4567-e12b-12d1-a456-426655440000", "Fulano de Tal", "BRASILIA", None, True)


def test_crc_adulterado():
    adulterado = PIX.replace("Fulano de Tal", "Fulano de Taa")
    assert [s.id for s in analisar_pix(adulterado, "", [])] == ["pix.crc_invalido"]


def test_malformado():
    assert [s.id for s in analisar_pix("000201ZZZZ63040000", "", [])] == ["pix.malformado"]


def test_tipos_de_chave():
    chaves = ["12345678901", "12345678000199", "a@b.com", "+5511999998888",
              "123e4567-e12b-12d1-a456-426655440000"]
    assert [tipo_chave(c) for c in chaves] == ["cpf", "cnpj", "email", "telefone", "aleatoria"]


def test_empresa_com_chave_cpf():
    pix_cpf = montar_pix(chave="12345678901", nome="MARIA SOUZA")
    ids = {s.id for s in analisar_pix(pix_cpf, "Correios: pague a taxa de entrega", ["Correios"])}
    assert ids == {"pix.chave_cpf_empresa", "pix.nome_divergente"}


def test_pix_legitimo_de_empresa_sem_sinais():
    pix = montar_pix(chave="12345678000199", nome="CORREIOS")
    assert analisar_pix(pix, "Correios: pagamento", ["Correios"]) == []


def test_qr_dinamico_mostra_dominio():
    pix_din = montar_pix(url="pix.exemplo-psp.com/qr/v2/abc")
    s = analisar_pix(pix_din, "", [])
    assert s[0].id == "pix.qr_dinamico" and s[0].evidencia == "pix.exemplo-psp.com"


def test_normalizar():
    assert normalizar("  Você   GANHOU ") == "voce ganhou"
