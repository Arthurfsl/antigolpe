import importlib.util
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("avaliar", RAIZ / "scripts/avaliar.py")
avaliar_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(avaliar_mod)


def test_corpus_tem_tamanho_minimo():
    m = avaliar_mod.avaliar(RAIZ / "tests/corpus/corpus.yaml")
    assert m["golpes"] >= 40 and m["legitimas"] >= 20


def test_metas_do_corpus():
    m = avaliar_mod.avaliar(RAIZ / "tests/corpus/corpus.yaml")
    assert m["recall"] >= 0.85, m["erros"]
    assert m["taxa_alto_risco_legitimas"] <= 0.10, m["erros"]
