from motor.texto import analisar_texto


def ids(texto):
    return {s.id for s in analisar_texto(texto)}


def test_falso_parente_sem_acento_e_maiusculas():
    texto = "OI MAE, TROQUEI DE NUMERO. PODE FAZER UM PIX PRA MIM? E URGENTE"
    assert ids(texto) == {"texto.falso_parente", "texto.urgencia"}


def test_falsa_taxa_com_acentos():
    assert "texto.falsa_taxa" in ids("Sua encomenda está retida. Pague a taxa de R$ 9,90")


def test_mensagem_normal_sem_sinais():
    assert analisar_texto("Oi, vamos almoçar amanhã às 12h?") == []


def test_grupo_unico_nao_basta():
    assert analisar_texto("Paguei a taxa do condomínio") == []


def test_palavra_inteira():
    assert analisar_texto("Vou devagar, ando 5 km por dia") == []


def test_pede_codigo():
    assert "texto.pede_codigo" in ids("Me passa o código que chegou no seu SMS")


def test_falsa_central():
    assert "texto.falsa_central" in ids("Central de segurança: identificamos compra suspeita")


def test_falso_advogado():
    texto = "Sou advogado do seu processo, pague as custas para liberar"
    assert "texto.falso_advogado" in ids(texto)


def test_dinheiro_facil():
    assert "texto.dinheiro_facil" in ids("Parabéns, você ganhou um prêmio!")


def test_falso_emprego():
    assert "texto.falso_emprego" in ids("Renda extra: ganhe R$ 300 por dia para curtir vídeos")


def test_sinal_tem_evidencia_e_texto_simples():
    s = analisar_texto("troquei de numero, me faz um pix")[0]
    assert s.evidencia == "pix" and s.titulo and s.explicacao


# --- Correções da revisão final ---

def test_sms_de_codigo_do_banco_nao_e_alarme():
    assert analisar_texto("Seu codigo de acesso e 123456. Nao informe este codigo a ninguem") == []


def test_entrega_gratis_nao_e_falsa_taxa():
    assert analisar_texto("Entrega gratis, sem taxa de entrega para sua encomenda!") == []
