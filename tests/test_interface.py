from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from motor.reputacao import ConsultasVazias

RAIZ = Path(__file__).resolve().parent.parent


@pytest.fixture
def client():
    return TestClient(create_app(ConsultasVazias()))


def test_inicio_tem_pergunta_campo_e_botoes(client):
    html = client.get("/").text
    for t in ["Recebeu uma mensagem estranha?",
              "Cole a mensagem, o link ou o código Pix aqui",
              'id="colar"', "Verificar",
              "Esta ferramenta ajuda, mas não garante. Na dúvida, fale com o seu banco pelos "
              "canais oficiais."]:
        assert t in html


def test_resultado_escapa_html_e_nao_cria_links(client):
    conteudo = '<script>x</script> veja <a href="http://a.com">a</a> itau-x.com'
    html = client.post("/analisar", data={"conteudo": conteudo}).text
    assert "<script>x</script>" not in html
    assert 'href="http' not in html and "itau-x[.]com" in html


def test_resultado_tem_icone_texto_e_botoes(client):
    html = client.post("/analisar", data={"conteudo": "troquei de numero, me faz um pix"}).text
    for t in ["🛑", "Alto risco", 'id="ouvir"', 'id="pedir-ajuda"', "Verificar outra mensagem",
              'data-nivel="Alto risco"']:
        assert t in html


@pytest.mark.parametrize("conteudo,icone", [("oi, tudo bem?", "🔎"),
                                            ("Parabéns, você ganhou um prêmio!", "⚠️")])
def test_icone_por_nivel(client, conteudo, icone):
    assert icone in client.post("/analisar", data={"conteudo": conteudo}).text


def test_bloco_pix_avisa_para_conferir_no_banco(client):
    from conftest import PIX_OFICIAL
    html = client.post("/analisar", data={"conteudo": PIX_OFICIAL}).text
    assert "O código diz: R$ valor livre para Fulano de Tal, de BRASILIA." in html
    assert "Confira se o nome é o mesmo que aparece no app do seu banco antes de confirmar." in html


def test_sem_script_inline(client):
    for html in [client.get("/").text,
                 client.post("/analisar", data={"conteudo": "oi"}).text]:
        assert "<script>" not in html and "onclick" not in html


def test_css_tamanhos_minimos():
    css = (RAIZ / "app/static/estilo.css").read_text()
    assert "font-size: 125%" in css and "min-height: 48px" in css


def test_nao_mostra_termo_normalizado_sem_acento(client):
    html = client.post("/analisar", data={"conteudo": "Parabéns, você ganhou um prêmio!"}).text
    assert "voce ganhou" not in html


def test_nenhum_sinal_nao_usa_icone_de_aprovado(client):
    html = client.post("/analisar", data={"conteudo": "oi, tudo bem?"}).text
    assert "✅" not in html and "🔎" in html
