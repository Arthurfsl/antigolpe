from datetime import UTC, datetime, timedelta

import httpx
import pytest

from motor.reputacao import ConsultasHttp, ConsultasVazias, analisar_reputacao

pytestmark = pytest.mark.respx(assert_all_mocked=True, assert_all_called=False)

SB = "https://safebrowsing.googleapis.com/v4/threatMatches:find"


class FakeConsultas:
    def __init__(self, perigosas=(), idades=None):
        self.perigosas, self.idades = set(perigosas), idades or {}

    def urls_perigosas(self, urls):
        return {u for u in urls if u in self.perigosas}

    def idade_dominio_dias(self, dominio):
        return self.idades.get(dominio)


def hoje_menos(dias):
    return (datetime.now(UTC) - timedelta(days=dias)).strftime("%Y-%m-%dT%H:%M:%SZ")


def test_safe_browsing_marca_url(respx_mock):
    respx_mock.post(url__startswith=SB).respond(
        json={"matches": [{"threat": {"url": "http://mal.example/x"}}]})
    c = ConsultasHttp("CHAVE")
    assert c.urls_perigosas(["http://mal.example/x", "https://ok.example"]) == {
        "http://mal.example/x"}


def test_safe_browsing_url_sem_esquema(respx_mock):
    respx_mock.post(url__startswith=SB).respond(
        json={"matches": [{"threat": {"url": "http://mal.example/x"}}]})
    assert ConsultasHttp("CHAVE").urls_perigosas(["mal.example/x"]) == {"mal.example/x"}


def test_sinal_safe_browsing_tem_atribuicao():
    s = analisar_reputacao(["http://mal.example/x"],
                           FakeConsultas(perigosas={"http://mal.example/x"}))
    assert s[0].id == "rep.safe_browsing" and s[0].gravidade == "alta"
    assert "possivelmente" in s[0].titulo.lower() and "Google Safe Browsing" in s[0].explicacao


def test_rdap_br_dominio_novo(respx_mock):
    respx_mock.get("https://rdap.registro.br/domain/golpe.com.br").respond(
        json={"events": [{"eventAction": "registration", "eventDate": hoje_menos(5)}]})
    assert ConsultasHttp(None).idade_dominio_dias("golpe.com.br") == 5


def test_rdap_outros_usa_rdap_org(respx_mock):
    respx_mock.get("https://rdap.org/domain/velho.com").respond(
        json={"events": [{"eventAction": "registration", "eventDate": hoje_menos(400)}]})
    assert ConsultasHttp(None).idade_dominio_dias("velho.com") == 400


def test_dominio_novo_vira_sinal_medio():
    s = analisar_reputacao(["https://novo.com/a"], FakeConsultas(idades={"novo.com": 29}))
    assert [(x.id, x.gravidade) for x in s] == [("rep.dominio_novo", "media")]


def test_dominio_com_30_dias_nao_e_sinal():
    assert analisar_reputacao(["https://x.com"], FakeConsultas(idades={"x.com": 30})) == []


def test_sem_chave_nao_chama_safe_browsing(respx_mock):
    assert ConsultasHttp(None).urls_perigosas(["https://a.com"]) == set()


def test_timeout_e_erro_viram_ausencia(respx_mock):
    respx_mock.get(url__startswith="https://rdap.org/").mock(side_effect=httpx.ConnectTimeout)
    respx_mock.post(url__startswith=SB).respond(status_code=500)
    c = ConsultasHttp("CHAVE")
    assert c.idade_dominio_dias("a.com") is None and c.urls_perigosas(["a.com"]) == set()


def test_nunca_acessa_url_do_usuario(respx_mock):
    respx_mock.post(url__startswith=SB).respond(json={})
    respx_mock.get(url__startswith="https://rdap.org/").respond(json={"events": []})
    analisar_reputacao(["http://mal.example/x"], ConsultasHttp("CHAVE"))
    hosts = {str(c.request.url.host) for c in respx_mock.calls}
    assert hosts <= {"safebrowsing.googleapis.com", "rdap.org"}


def test_consultas_vazias():
    assert analisar_reputacao(["https://a.com"], ConsultasVazias()) == []


def test_prazo_total_das_consultas():
    import time

    class Lenta(FakeConsultas):
        def idade_dominio_dias(self, dominio):
            time.sleep(2)
            return 1

    inicio = time.perf_counter()
    sinais = analisar_reputacao([f"https://s{i}.com" for i in range(5)], Lenta(), prazo=0.5)
    assert time.perf_counter() - inicio < 1.5 and sinais == []


def test_url_malformada_nao_quebra_reputacao():
    assert analisar_reputacao(["https://[evil.com/x"], ConsultasVazias()) == []
