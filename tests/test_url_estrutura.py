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


# --- Correções da revisão final ---

@pytest.mark.parametrize("url", ["https://itau.com.br@evil.com/login",
                                 "https://evil.com\\@itau.com.br/login"])
def test_truque_do_arroba_e_barra_invertida_sao_alto_risco(url):
    gravs = {s.gravidade for s in analisar_url(url, MARCAS)}
    assert "alta" in gravs


@pytest.mark.parametrize("url", ["https://[evil.com/x", "https://evil.com＃x.itau.com.br"])
def test_url_malformada_nao_quebra_e_vira_sinal(url):
    assert [s.id for s in analisar_url(url, MARCAS)] == ["url.malformado"]


@pytest.mark.parametrize("url", ["https://ltau.com.br/login", "https://itaú.com.br"])
def test_typosquat_curto_e_acento(url):
    assert {s.id for s in analisar_url(url, MARCAS)} & {"url.parecido_oficial",
                                                        "url.marca_imitada"}


def test_host_com_letras_nao_ascii_vira_sinal():
    assert "url.punycode" in {s.id for s in analisar_url("https://itaú.com.br", MARCAS)}


@pytest.mark.parametrize("url", ["https://receitas.globo.com/bolo", "caixadesapato.com.br"])
def test_palavra_comum_nao_imita_marca(url):
    assert analisar_url(url, MARCAS) == []
