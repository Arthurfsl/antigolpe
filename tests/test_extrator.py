from conftest import PIX_OFICIAL as PIX

from motor.extrator import extrair


def test_url_com_e_sem_esquema():
    e = extrair("Acesse https://a.com/x ou itau-seguro.com/login ou bit.ly/abc agora")
    assert e.urls == ["https://a.com/x", "itau-seguro.com/login", "bit.ly/abc"]


def test_ignora_email_e_numero_decimal():
    assert extrair("fale com joao@gmail.com, valor 10.50").urls == []


def test_maximo_10_links():
    texto = " ".join(f"site{i}.com" for i in range(15))
    assert len(extrair(texto).urls) == 10


def test_pix_em_uma_linha():
    assert extrair(f"Pague: {PIX} obrigado").pix == [PIX]


def test_pix_quebrado_pelo_whatsapp():
    quebrado = PIX[:40] + "\n" + PIX[40:90] + "\r\n" + PIX[90:]
    assert extrair(quebrado).pix == [PIX]


def test_pix_nao_vira_url():
    assert extrair(PIX).urls == []


# --- Correções da revisão final ---
from conftest import montar_pix  # noqa: E402


def test_pix_com_6304_dentro_da_chave_nao_e_cortado():
    pix = montar_pix(chave="+5511963041234", nome="JOAO")
    assert extrair(f"Pague: {pix}").pix == [pix]


def test_pix_depois_de_000201_solto_no_texto():
    assert extrair(f"Pedido 000201 confirmado. Pague: {PIX}").pix == [PIX]


def test_pix_quebrado_com_recuo():
    assert extrair(PIX[:50] + "\n   " + PIX[50:]).pix == [PIX]


def test_link_com_acento_sem_esquema():
    assert extrair("entre em itaú-seguro.com/x agora").urls == ["itaú-seguro.com/x"]
