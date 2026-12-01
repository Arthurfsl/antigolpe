from motor.sinais import NivelRisco, desarmar_url


def test_desarmar_url_https():
    assert desarmar_url("https://itau-seguro.com/login") == "hxxps://itau-seguro[.]com/login"


def test_desarmar_url_sem_esquema():
    assert desarmar_url("bit.ly/abc") == "bit[.]ly/abc"


def test_textos_dos_niveis():
    assert [n.value for n in NivelRisco] == ["Alto risco", "Atenção", "Nenhum sinal encontrado"]
