import pytest

from motor.url_estrutura import analisar_url, carregar_marcas

MARCAS = carregar_marcas()

CASOS = [
    ("https://www.itau.com.br/login", set()),
    ("itau-atualizacao.com", {"url.marca_imitada"}),
    ("https://itau.com.br.seguro-acesso.xyz/x", {"url.marca_imitada", "url.tld_incomum"}),
    ("nubamk.com.br", {"url.parecido_oficial"}),
    ("http://189.20.10.5/pix", {"url.ip", "url.sem_https"}),
    ("bit.ly/abc", {"url.encurtador"}),
    ("https://xn--ita-4na.com", {"url.punycode"}),
    ("https://gov.br.consulta-cpf.online", {"url.marca_imitada", "url.tld_incomum"}),
    ("https://www.gov.br/receitafederal", set()),
    ("https://www.detran.sp.gov.br", set()),
    ("https://bh.com.br", set()),
]


@pytest.mark.parametrize("url,esperado", CASOS)
def test_sinais_por_url(url, esperado):
    assert {s.id for s in analisar_url(url, MARCAS)} == esperado


def test_evidencia_desarmada():
    s = analisar_url("itau-atualizacao.com", MARCAS)[0]
    assert s.evidencia == "itau-atualizacao[.]com"


def test_lista_de_marcas_tem_as_principais():
    nomes = {m.nome for m in MARCAS}
    assert {"Itaú", "Nubank", "Correios", "gov.br", "Caixa"} <= nomes and len(MARCAS) >= 20
