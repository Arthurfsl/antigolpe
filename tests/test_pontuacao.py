import pytest

from motor.pontuacao import classificar
from motor.sinais import Gravidade, Sinal


def sinal(g, id_="x", evidencia=""):
    return Sinal(id_, "teste", Gravidade(g), "t", "e", evidencia)


@pytest.mark.parametrize("gravs,nivel", [
    (["alta"], "Alto risco"), (["media", "media"], "Alto risco"), (["media"], "Atenção"),
    (["baixa", "baixa"], "Atenção"), ([], "Nenhum sinal encontrado")])
def test_regra_de_pontuacao(gravs, nivel):
    sinais = [sinal(g, id_=f"s{i}") for i, g in enumerate(gravs)]
    assert classificar(sinais, []).nivel == nivel


def test_ordena_por_gravidade_e_remove_duplicados():
    r = classificar([sinal("baixa", "b"), sinal("media", "m"), sinal("alta", "a", "x"),
                     sinal("alta", "a", "x")], [])
    assert [s.id for s in r.sinais] == ["a", "m", "b"]


def test_media_duplicada_nao_vira_alto_risco():
    assert classificar([sinal("media", "m", "e"), sinal("media", "m", "e")], []).nivel == "Atenção"


def test_passos_no_maximo_3_e_nunca_dizem_seguro_sozinho():
    for g in ["alta", "media", "baixa"]:
        assert 1 <= len(classificar([sinal(g)], []).passos) <= 3
    nenhum = classificar([], []).passos
    assert nenhum[0] == "Não encontramos sinais de golpe, mas isso não garante que seja seguro."
