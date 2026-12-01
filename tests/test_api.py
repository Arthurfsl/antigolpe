import logging

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from motor.reputacao import ConsultasHttp, ConsultasVazias


@pytest.fixture
def client():
    return TestClient(create_app(ConsultasVazias()))


class ConsultasQueExplodem:
    def urls_perigosas(self, urls):
        raise RuntimeError("fora do ar")

    def idade_dominio_dias(self, dominio):
        raise RuntimeError("fora do ar")


def test_api_ok(client):
    r = client.post("/api/analisar", json={"conteudo": "oi"})
    assert r.status_code == 200 and r.json()["nivel"] == "Nenhum sinal encontrado"


def test_api_devolve_sinais_passos_e_pix(client):
    j = client.post("/api/analisar", json={"conteudo": "troquei de numero, me faz um pix"}).json()
    assert j["nivel"] == "Alto risco" and j["sinais"][0]["id"] == "texto.falso_parente"
    assert len(j["passos"]) == 3 and j["pix"] == []


def test_vazio_400(client):
    r = client.post("/api/analisar", json={"conteudo": "   "})
    assert r.status_code == 400 and r.json()["erro"] == "Cole uma mensagem para verificar."


def test_acima_de_5000_413(client):
    r = client.post("/api/analisar", json={"conteudo": "a" * 5001})
    assert r.status_code == 413
    assert r.json()["erro"] == "Mensagem muito longa: cole até 5.000 caracteres."


def test_exatamente_5000_ok(client):
    assert client.post("/api/analisar", json={"conteudo": "a" * 5000}).status_code == 200


def test_formulario_html(client):
    r = client.post("/analisar", data={"conteudo": "troquei de numero, me faz um pix"})
    assert r.status_code == 200 and "Alto risco" in r.text


def test_formulario_vazio_mostra_aviso(client):
    r = client.post("/analisar", data={"conteudo": ""})
    assert r.status_code == 400 and "Cole uma mensagem para verificar." in r.text


def test_cabecalhos_de_seguranca(client):
    h = client.get("/").headers
    assert "default-src 'self'" in h["content-security-policy"]
    assert "frame-ancestors 'none'" in h["content-security-policy"]
    assert h["x-content-type-options"] == "nosniff" and h["referrer-policy"] == "no-referrer"


def test_conteudo_e_chave_nao_vao_para_log(caplog, respx_mock):
    respx_mock.post(url__startswith="https://safebrowsing.googleapis.com").respond(json={})
    respx_mock.get(url__startswith="https://rdap.org/").respond(json={"events": []})
    caplog.set_level(logging.INFO)
    c = TestClient(create_app(ConsultasHttp("CHAVE-SECRETA")))
    c.post("/api/analisar", json={"conteudo": "SEGREDO-123 troquei de numero itau-x.com"})
    assert "SEGREDO-123" not in caplog.text and "CHAVE-SECRETA" not in caplog.text
    assert "itau-x" not in caplog.text


def test_rate_limit():
    c = TestClient(create_app(ConsultasVazias()))
    codigos = [c.post("/api/analisar", json={"conteudo": "oi"}).status_code for _ in range(21)]
    assert codigos[:20] == [200] * 20 and codigos[20] == 429
    r = c.post("/api/analisar", json={"conteudo": "oi"})
    assert "Espere um minuto" in r.json()["erro"]


def test_api_externa_quebrada_nao_da_500():
    c = TestClient(create_app(ConsultasQueExplodem()))
    r = c.post("/api/analisar", json={"conteudo": "veja itau-x.com"})
    assert r.status_code == 200 and r.json()["nivel"] == "Alto risco"


@pytest.mark.parametrize("extra", ["https://[evil.com/x", "https://evil.com＃x.itau.com.br"])
def test_entrada_malformada_nunca_da_500(client, extra):
    r = client.post("/api/analisar", json={"conteudo": "troquei de numero, pix " + extra})
    assert r.status_code == 200 and r.json()["nivel"] == "Alto risco"


def test_pix_com_url_malformada_nunca_da_500(client):
    from conftest import montar_pix
    r = client.post("/api/analisar", json={"conteudo": montar_pix(url="[ab")})
    assert r.status_code == 200


def test_dockerfile_nao_confia_em_qualquer_proxy():
    from pathlib import Path
    texto = (Path(__file__).resolve().parent.parent / "Dockerfile").read_text()
    assert "forwarded-allow-ips='*'" not in texto and "FORWARDED_ALLOW_IPS" in texto
