"""Mede a taxa de acerto do motor no corpus rotulado.

Uso: python scripts/avaliar.py [caminho/do/corpus.yaml]

- Golpe detectado = nível diferente de "Nenhum sinal encontrado" (recall).
- Falso positivo = mensagem legítima classificada como "Alto risco".
A análise roda offline (sem Safe Browsing nem RDAP), então mede só as regras locais.
"""

from __future__ import annotations

import sys
from pathlib import Path

import yaml

from motor import analisar
from motor.reputacao import ConsultasVazias
from motor.sinais import NivelRisco

CORPUS_PADRAO = Path(__file__).resolve().parent.parent / "tests/corpus/corpus.yaml"


def avaliar(caminho: Path) -> dict:
    itens = yaml.safe_load(Path(caminho).read_text(encoding="utf-8"))
    golpes = [i for i in itens if i["golpe"]]
    legitimas = [i for i in itens if not i["golpe"]]
    erros: list[str] = []
    detectados = alto_legitimas = aviso_legitimas = 0
    por_tipo: dict[str, list[int]] = {}

    for item in golpes:
        nivel = analisar(item["texto"], ConsultasVazias()).nivel
        acertou = nivel != NivelRisco.NENHUM
        detectados += acertou
        contagem = por_tipo.setdefault(item.get("tipo", "outro"), [0, 0])
        contagem[0] += acertou
        contagem[1] += 1
        if not acertou:
            erros.append(f"NÃO DETECTOU ({item.get('tipo')}): {item['texto'][:70]}")

    for item in legitimas:
        nivel = analisar(item["texto"], ConsultasVazias()).nivel
        aviso_legitimas += nivel != NivelRisco.NENHUM
        if nivel == NivelRisco.ALTO:
            alto_legitimas += 1
            erros.append(f"FALSO ALARME: {item['texto'][:70]}")

    return {
        "golpes": len(golpes),
        "legitimas": len(legitimas),
        "recall": detectados / len(golpes) if golpes else 0.0,
        "taxa_alto_risco_legitimas": alto_legitimas / len(legitimas) if legitimas else 0.0,
        "taxa_aviso_legitimas": aviso_legitimas / len(legitimas) if legitimas else 0.0,
        "por_tipo": por_tipo,
        "erros": erros,
    }


def main() -> None:
    caminho = Path(sys.argv[1]) if len(sys.argv) > 1 else CORPUS_PADRAO
    m = avaliar(caminho)
    print(f"Golpes no corpus:        {m['golpes']}")
    print(f"Mensagens legítimas:     {m['legitimas']}")
    print(f"Golpes detectados:       {m['recall']:.0%}")
    print(f"Legítimas em Alto risco: {m['taxa_alto_risco_legitimas']:.0%}")
    print(f"Legítimas com aviso:     {m['taxa_aviso_legitimas']:.0%} (Atenção ou Alto risco)")
    print("\nDetecção por tipo de golpe:")
    for tipo, (ok, total) in sorted(m["por_tipo"].items()):
        print(f"  {tipo:<18} {ok}/{total}")
    if m["erros"]:
        print("\nErros:")
        for e in m["erros"]:
            print("  - " + e)


if __name__ == "__main__":
    main()
