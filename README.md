# Anti-Golpe 🛑

> **In English:** a scam checker built for Brazilians. Paste a suspicious message, link or Pix "copy and paste" code and get a risk level with every warning sign explained in plain Portuguese. It's an explainable rule engine plus threat-intel lookups (no black-box AI), with an accessible interface designed for elderly users. Python, FastAPI, tested end to end.

**Cole uma mensagem, link ou Pix suspeito e veja os sinais de golpe explicados de forma simples.**

<p align="center">
  <img src="docs/img/inicio.png" width="260" alt="Tela inicial: Recebeu uma mensagem estranha? Campo para colar e botões Colar e Verificar">
  <img src="docs/img/alto-risco.png" width="260" alt="Resultado Alto risco com os motivos e o que fazer agora">
  <img src="docs/img/atencao.png" width="260" alt="Resultado Atenção para uma promessa de prêmio">
</p>

## O problema

- O Brasil registrou cerca de **34 bilhões de tentativas de golpe digital** em 12 meses (GASA, *O Estado dos Golpes no Brasil 2026*).
- Os golpes chegam principalmente pelo **WhatsApp**, usam o **Pix** e seguem **padrões previsíveis**: falso parente, falsa central do banco, falsa taxa dos Correios, promessa de dinheiro fácil (Observatório Lupa, *A Jornada dos Golpes*, 2026).
- Os verificadores que existem são genéricos, muitos só funcionam em inglês, e quase nenhum **explica** o porquê.

## O que ele faz

| Você cola | Ele verifica |
|---|---|
| **Texto da mensagem** | 8 tipos de golpe comuns no Brasil (base: *Cartilha de Tipologia de Fraudes e Golpes* do Ministério da Justiça), pedido de código/senha, pressa artificial |
| **Link** | Imitação de 21 marcas brasileiras (bancos, gov.br, Correios, lojas), endereço quase igual ao oficial, letras disfarçadas (punycode), IP no lugar do nome, encurtador, final de endereço suspeito, falta de https, site criado há menos de 30 dias, listas de sites perigosos do Google |
| **Pix Copia e Cola** | Lê o código no padrão do Banco Central, confere se foi adulterado (CRC16) e cruza com a mensagem: empresa pedindo Pix para **CPF de pessoa física**? Nome do recebedor diferente da empresa citada? |

E responde com **🛑 Alto risco**, **⚠️ Atenção** ou **🔎 Nenhum sinal encontrado**, cada motivo explicado e no máximo 3 passos do que fazer. Nunca diz "seguro".

### Pensado para pessoas idosas

Idosos estão entre os mais atingidos, então a interface foi feita para eles:
- uma tela e uma tarefa, botão **Colar** com um toque;
- fonte **Atkinson Hyperlegible** (criada pelo Braille Institute para baixa visão), texto base de 20px, botões de 48px ou mais;
- resultado em formato de **placa**: ícone + cor + texto, sem depender só da cor;
- botão **🔊 Ouvir**, que lê o resultado em voz alta;
- botão **💬 Pedir ajuda**, que manda o resultado (não a mensagem) para um familiar no WhatsApp;
- verificação automática de acessibilidade (axe) no CI.

## Como funciona

```
 Texto / link / Pix
        │
        ▼
   FastAPI  ── limite de tamanho, limite de uso por IP, nada vai para o log
        │
        ▼
   motor.analisar()
   ├── extrator      → acha links (mesmo sem https://) e códigos Pix (mesmo quebrados em linhas)
   ├── texto         → regras por tipologia (YAML), sem acento e sem diferenciar maiúsculas
   ├── url_estrutura → análise do endereço, sem acessar o link
   ├── pix           → decodifica o BR Code (EMV) e confere o CRC16
   └── reputacao     → Google Safe Browsing + idade do domínio (RDAP do Registro.br)
        │
        ▼
   pontuacao → nível de risco + "o que fazer agora"
```

**Por que regras explicáveis e não IA?** Pesquisas recentes mostram que detectores de phishing baseados em modelos de linguagem podem ser enganados por **injeção de prompt** escondida na própria mensagem. Regras são testáveis, explicáveis e não custam nada por uso. A IA entra na v2 só como segunda opinião.

## Decisões de segurança

- **Links disfarçados:** o endereço é lido do jeito que o navegador lê, então truques como `https://banco.com.br@golpe.com` são pegos. Entrada malformada nunca derruba o servidor.
- **Sem SSRF:** o servidor **nunca** acessa os links colados. Só conversa com três serviços fixos, e um teste garante isso.
- **Sem XSS:** escape automático, CSP sem script inline, links exibidos "desarmados" (`hxxps://exemplo[.]com`).
- **Privacidade (LGPD):** nenhuma mensagem é salva nem registrada em log. Nem a chave da API nem o domínio colado aparecem no log (teste cobre isso).
- **Resiliência:** se um serviço externo cair, a análise continua sem aquele sinal.
- **Honestidade:** o nome dentro do Pix é tratado como *declarado*, não verificado. A pessoa é orientada a conferir no app do banco.
- **No repositório:** `ruff`, `bandit` e testes no CI; Dependabot; [SECURITY.md](SECURITY.md); [modelo de ameaças](docs/modelo-de-ameacas.md).

## Métricas

Medidas num corpus de **45 golpes** (9 tipologias) e **26 mensagens legítimas**, com a análise rodando offline (só as regras locais):

| Métrica | Resultado | Meta |
|---|---|---|
| Golpes detectados (Atenção ou Alto risco) | **100%** (45/45) | ≥ 85% |
| Legítimas marcadas como Alto risco | **0%** (0/26) | ≤ 10% |
| Legítimas com algum aviso | 4% (1/26) | — |

⚠️ **Leia com cuidado:** o corpus foi escrito a partir de padrões públicos pela mesma pessoa que escreveu as regras, então esses números são **otimistas**. Golpes novos ou reescritos podem passar. Quer ajudar? Abra uma issue com um exemplo real de golpe (sem dados pessoais).

Para rodar: `python scripts/avaliar.py`

## Rodando localmente

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
uvicorn app.main:app --reload          # http://127.0.0.1:8000
pytest                                  # testes
pytest -m acessibilidade                # axe (precisa de: playwright install chromium)
```

Opcional: `export SAFE_BROWSING_API_KEY=...` ([como obter](https://developers.google.com/safe-browsing/v4/get-started)). Sem a chave, essa consulta é simplesmente pulada.

Com Docker: `docker build -t anti-golpe . && docker run -p 8000:8000 anti-golpe`

Há também uma API: `POST /api/analisar` com `{"conteudo": "..."}`, documentada em `/api/docs`.

## Próximos passos

- **v1.1:** seguir links encurtados até o destino, com proteção contra SSRF a cada salto.
- **v2:** bot de Telegram e WhatsApp usando o mesmo motor; IA como segunda opinião, com defesa contra injeção de prompt e comparação de métricas com e sem IA.
- **v3:** leitura de prints (OCR); comunidade reportando golpes novos.

## Licença

Código sob [MIT](LICENSE). A fonte Atkinson Hyperlegible é do Braille Institute, sob [SIL Open Font License](app/static/fontes/OFL.txt).

---

*Avisos de links perigosos usam o Google Safe Browsing. Nenhuma lista é perfeita: a ferramenta ajuda, mas não garante.*
