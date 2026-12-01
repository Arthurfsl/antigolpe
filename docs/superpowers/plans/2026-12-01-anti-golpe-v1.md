# Anti-Golpe v1 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Site em que a pessoa cola uma mensagem, link ou Pix Copia e Cola suspeito e recebe nível de risco, sinais explicados e o que fazer, com interface acessível para idosos.

**Architecture:** Um pacote Python puro `motor/` (extrator → analisadores de texto, URL, Pix e reputação → pontuação) que devolve um `Resultado`. O app FastAPI em `app/` só valida a entrada, chama `motor.analisar()` e renderiza HTML (Jinja2) ou JSON. As consultas externas (Safe Browsing, RDAP) ficam atrás de um protocolo `Consultas`, injetável e falsificável nos testes.

**Tech Stack:** Python 3.12, FastAPI, Jinja2, httpx, PyYAML, tldextract (lista de sufixos embutida), slowapi; dev: pytest, respx, ruff, bandit, playwright + axe-playwright-python.

**Spec:** `docs/superpowers/specs/2026-12-01-verificador-golpes-design.md`

## Global Constraints

- Python `>=3.12`. Todo o texto voltado ao usuário em português do Brasil, sem termos técnicos.
- Níveis de risco, com textos exatos: `Alto risco`, `Atenção`, `Nenhum sinal encontrado`. A palavra "seguro" nunca aparece como veredito.
- Entrada: no máximo **5.000 caracteres** e **10 links** analisados por requisição (links além do 10º são ignorados).
- O servidor **nunca** faz requisição de rede para uma URL fornecida pelo usuário. Só fala com `safebrowsing.googleapis.com`, `rdap.registro.br` e `rdap.org`.
- O conteúdo enviado **nunca** é salvo nem aparece em log.
- Avisos do Safe Browsing usam linguagem qualificada ("possivelmente") e atribuição ao Google com link para `https://developers.google.com/safe-browsing/v4/advisory`.
- Domínio com menos de **30 dias** = sinal de gravidade média.
- Links exibidos sempre "desarmados" (`hxxps://exemplo[.]com`) e nunca clicáveis.
- Pontuação: qualquer sinal `alta` → Alto risco; 2+ `media` → Alto risco; 1 `media` → Atenção; só `baixa` → Atenção; nenhum → Nenhum sinal encontrado.
- Interface: texto base ≥ 20px, área de toque ≥ 48px, contraste WCAG 2.2 AA no mínimo, resultado com ícone + cor + texto, "o que fazer" com no máximo 3 passos.
- Metas do corpus: recall ≥ 85% nos golpes; ≤ 10% das mensagens legítimas classificadas como "Alto risco".
- Chave do Safe Browsing só em variável de ambiente `SAFE_BROWSING_API_KEY`. Sem chave, o analisador simplesmente não roda.

## Review Focus

1. **Link sem `https://`** ("itau-seguro.com/x", "bit.ly/abc"), que é como chega no WhatsApp: precisa ser reconhecido como link. Teste na Task 2.
2. **Pix Copia e Cola quebrado em várias linhas** pelo WhatsApp: precisa ser remontado antes de validar o CRC. Testes nas Tasks 2 e 3.
3. **Texto sem acento ou em MAIÚSCULAS** ("VOCE GANHOU", "troquei de numero"): as regras precisam casar mesmo assim. Teste na Task 5.
4. **API externa fora do ar, lenta ou sem chave configurada**: a análise continua e só omite aqueles sinais, sem erro 500. Testes nas Tasks 6 e 8.
5. **Entrada com HTML/script** (`<script>`, `<a href>`): aparece escapada no resultado e nenhum link fica clicável. Teste na Task 9.

## File Structure

```
pyproject.toml  LICENSE  .gitignore  README.md  SECURITY.md  Dockerfile
.github/workflows/ci.yml  .github/dependabot.yml
docs/modelo-de-ameacas.md
motor/__init__.py          analisar() — orquestra tudo
motor/sinais.py            Gravidade, Sinal, NivelRisco, BRCode, Resultado, desarmar_url()
motor/extrator.py          extrair() — URLs e códigos Pix do texto
motor/pix.py               crc16_ccitt(), decodificar_brcode(), tipo_chave(), analisar_pix()
motor/url_estrutura.py     carregar_marcas(), analisar_url()
motor/texto.py             normalizar(), analisar_texto()
motor/reputacao.py         Consultas, ConsultasHttp, analisar_reputacao()
motor/pontuacao.py         classificar()
motor/regras/marcas.yaml   marcas brasileiras e domínios oficiais
motor/regras/tipologias.yaml  regras de texto por tipologia
app/main.py                create_app(), rotas, limites, cabeçalhos
app/templates/{base,inicio,resultado}.html
app/static/{estilo.css,app.js}
tests/test_*.py  tests/corpus/corpus.yaml  scripts/avaliar.py
```

---

### Task 1: Esqueleto do projeto, modelos de dados e CI

**Files:**
- Create: `pyproject.toml`, `LICENSE` (MIT, "Arthur" + 2026), `.gitignore` (Python padrão + `.env`), `.github/workflows/ci.yml`, `.github/dependabot.yml`, `motor/__init__.py` (vazio por ora), `motor/sinais.py`
- Test: `tests/test_sinais.py`

**Interfaces:**
- Produces:
  - `class Gravidade(StrEnum)`: `ALTA="alta"`, `MEDIA="media"`, `BAIXA="baixa"`
  - `@dataclass(frozen=True) class Sinal`: `id: str`, `categoria: str`, `gravidade: Gravidade`, `titulo: str`, `explicacao: str`, `evidencia: str = ""`
  - `class NivelRisco(StrEnum)`: `ALTO="Alto risco"`, `ATENCAO="Atenção"`, `NENHUM="Nenhum sinal encontrado"`
  - `@dataclass(frozen=True) class BRCode`: `chave: str | None`, `valor: str | None`, `nome: str | None`, `cidade: str | None`, `url_cobranca: str | None`, `crc_valido: bool`
  - `@dataclass(frozen=True) class Resultado`: `nivel: NivelRisco`, `sinais: list[Sinal]`, `passos: list[str]`, `pix: list[BRCode]`
  - `desarmar_url(url: str) -> str`

- [ ] **Step 1: Write the failing test** (`tests/test_sinais.py`)

```python
from motor.sinais import desarmar_url, NivelRisco

def test_desarmar_url_https():
    assert desarmar_url("https://itau-seguro.com/login") == "hxxps://itau-seguro[.]com/login"

def test_desarmar_url_sem_esquema():
    assert desarmar_url("bit.ly/abc") == "bit[.]ly/abc"

def test_textos_dos_niveis():
    assert [n.value for n in NivelRisco] == ["Alto risco", "Atenção", "Nenhum sinal encontrado"]
```

- [ ] **Step 2: Run** `pytest tests/test_sinais.py -v`. Expected: FAIL (`ModuleNotFoundError: motor`).
- [ ] **Step 3: Implement** `pyproject.toml` (projeto `anti-golpe`, deps de runtime e extra `[dev]` do Tech Stack, `package-data` incluindo `motor/regras/*.yaml`, config do ruff com `line-length = 100`) e `motor/sinais.py`. `desarmar_url` troca `http` por `hxxp` no esquema e `.` por `[.]` **só no host**.
- [ ] **Step 4: Run** `pip install -e ".[dev]" && pytest tests/test_sinais.py -v`. Expected: 3 passed.
- [ ] **Step 5: CI.** `ci.yml` em push/PR: setup-python 3.12 → `pip install -e ".[dev]"` → `ruff check .` → `bandit -r motor app -q` → `pytest -q`. `dependabot.yml`: ecossistemas `pip` e `github-actions`, semanal.
- [ ] **Step 6: Commit** `git add -A && git commit -m "chore: esqueleto do projeto, modelos de dados e CI"`

---

### Task 2: Extrator de links e códigos Pix

**Files:**
- Create: `motor/extrator.py`
- Test: `tests/test_extrator.py`

**Interfaces:**
- Produces: `@dataclass class Extraido: urls: list[str]; pix: list[str]` e `extrair(texto: str) -> Extraido`

- [ ] **Step 1: Write the failing tests**

```python
from motor.extrator import extrair

def test_url_com_e_sem_esquema():
    e = extrair("Acesse https://a.com/x ou itau-seguro.com/login ou bit.ly/abc agora")
    assert e.urls == ["https://a.com/x", "itau-seguro.com/login", "bit.ly/abc"]

def test_ignora_email_e_numero_decimal():
    assert extrair("fale com joao@gmail.com, valor 10.50").urls == []

def test_maximo_10_links():
    texto = " ".join(f"site{i}.com" for i in range(15))
    assert len(extrair(texto).urls) == 10

PIX = ("00020126580014br.gov.bcb.pix0136123e4567-e12b-12d1-a456-426655440000"
       "5204000053039865802BR5913Fulano de Tal6008BRASILIA62070503***63041D3D")

def test_pix_em_uma_linha():
    assert extrair(f"Pague: {PIX} obrigado").pix == [PIX]

def test_pix_quebrado_pelo_whatsapp():
    quebrado = PIX[:40] + "\n" + PIX[40:90] + "\r\n" + PIX[90:]
    assert extrair(quebrado).pix == [PIX]

def test_pix_nao_vira_url():
    assert extrair(PIX).urls == []
```

- [ ] **Step 2: Run** `pytest tests/test_extrator.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement** `extrair`. Pix: regex `000201.*?6304[0-9A-Fa-f]{4}` com `re.DOTALL`, depois remove `\r` e `\n` do trecho achado (não remover espaços: o nome tem espaços); retirar os trechos Pix do texto antes de buscar URLs. URLs: `https?://\S+` ou `domínio.tld[/caminho]` sem esquema, validando o sufixo com `tldextract.TLDExtract(suffix_list_urls=())` (lista embutida, sem rede); descartar quando precedido de `@`; tirar pontuação final (`.,;:!?)`); deduplicar mantendo a ordem; cortar em 10.
- [ ] **Step 4: Run** `pytest tests/test_extrator.py -v`. Expected: 6 passed.
- [ ] **Step 5: Commit** `git commit -am "feat: extrator de links e Pix"` (adicionar os arquivos novos antes).

---

### Task 3: Decodificador e analisador de Pix

**Files:**
- Create: `motor/pix.py`
- Test: `tests/test_pix.py`

**Interfaces:**
- Consumes: `Sinal`, `Gravidade`, `BRCode` (Task 1); `carregar_marcas()` (Task 4; nesta task, receber a lista de nomes de marca por parâmetro)
- Produces:
  - `crc16_ccitt(dados: str) -> str` (4 hex maiúsculos; poly `0x1021`, init `0xFFFF`)
  - `decodificar_brcode(codigo: str) -> BRCode` (lança `ValueError` se o TLV estiver malformado)
  - `tipo_chave(chave: str) -> Literal["cpf", "cnpj", "email", "telefone", "aleatoria"]`
  - `analisar_pix(codigo: str, texto: str, nomes_marcas: list[str]) -> list[Sinal]`

- [ ] **Step 1: Write the failing tests**

```python
from motor.pix import crc16_ccitt, decodificar_brcode, tipo_chave, analisar_pix
PIX = "...mesmo PIX oficial da Task 2..."  # CRC 1D3D

def test_crc_exemplo_oficial_bc():
    assert crc16_ccitt(PIX[:-4]) == "1D3D"

def test_decodifica_exemplo_oficial():
    b = decodificar_brcode(PIX)
    assert (b.chave, b.nome, b.cidade, b.valor, b.crc_valido) == (
        "123e4567-e12b-12d1-a456-426655440000", "Fulano de Tal", "BRASILIA", None, True)

def test_crc_adulterado():
    adulterado = PIX.replace("Fulano de Tal", "Fulano de Taa")
    sinais = analisar_pix(adulterado, "", [])
    assert [s.id for s in sinais] == ["pix.crc_invalido"]

def test_malformado():
    assert [s.id for s in analisar_pix("000201ZZZZ63040000", "", [])] == ["pix.malformado"]

def test_tipos_de_chave():
    assert [tipo_chave(c) for c in ["12345678901", "12345678000199", "a@b.com",
            "+5511999998888", "123e4567-e12b-12d1-a456-426655440000"]] == [
            "cpf", "cnpj", "email", "telefone", "aleatoria"]

def test_empresa_com_chave_cpf():
    pix_cpf = montar_pix(chave="12345678901", nome="MARIA SOUZA")  # helper do teste, usa crc16_ccitt
    ids = {s.id for s in analisar_pix(pix_cpf, "Correios: pague a taxa de entrega", ["Correios"])}
    assert ids == {"pix.chave_cpf_empresa", "pix.nome_divergente"}

def test_qr_dinamico_mostra_dominio():
    pix_din = montar_pix(url="pix.exemplo-psp.com/qr/v2/abc")
    s = analisar_pix(pix_din, "", [])
    assert s[0].id == "pix.qr_dinamico" and s[0].evidencia == "pix.exemplo-psp.com"
```

- [ ] **Step 2: Run** `pytest tests/test_pix.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement.** TLV: 2 dígitos de tag + 2 de tamanho + valor. Campos: tag `26` com subtags `00` (= `br.gov.bcb.pix`, sem distinção de maiúsculas), `01` (chave), `25` (URL); `54` valor; `59` nome; `60` cidade; `63` CRC sobre tudo até `6304` inclusive. Sinais:
  - `pix.malformado` (alta): TLV inválido ou sem `br.gov.bcb.pix`.
  - `pix.crc_invalido` (alta): CRC não confere (pare aqui; não avalie o resto).
  - `pix.chave_cpf_empresa` (alta): a chave é CPF e o texto cita alguma marca de `nomes_marcas` ou as palavras "empresa", "banco", "governo", "receita", "loja" (comparação via `normalizar`, Task 5; até lá, `casefold` + remoção de acentos).
  - `pix.nome_divergente` (media): o texto cita uma marca e o `nome` não contém essa marca.
  - `pix.qr_dinamico` (baixa): tem URL; `evidencia` = host da URL.
  - Explicações deixam claro que o nome no código pode ser falso e que é preciso conferir o nome no app do banco.
- [ ] **Step 4: Run** `pytest tests/test_pix.py -v`. Expected: 7 passed.
- [ ] **Step 5: Commit** `feat: decodificador e analisador de Pix Copia e Cola`

---

### Task 4: Análise estrutural de URL e lista de marcas

**Files:**
- Create: `motor/url_estrutura.py`, `motor/regras/marcas.yaml`
- Test: `tests/test_url_estrutura.py`

**Interfaces:**
- Produces:
  - `@dataclass(frozen=True) class Marca: nome: str; palavras: list[str]; dominios: list[str]`
  - `carregar_marcas() -> list[Marca]` (lê o YAML com `importlib.resources`)
  - `analisar_url(url: str, marcas: list[Marca]) -> list[Sinal]`

`marcas.yaml`, com ~20 entradas no formato `- nome: Itaú / palavras: [itau] / dominios: [itau.com.br]`. Lista mínima: Itaú, Bradesco, Banco do Brasil (`bb.com.br`), Caixa (`caixa.gov.br`), Santander, Nubank (`nubank.com.br`), Inter (`bancointer.com.br`, `inter.co`), C6, PicPay, Mercado Pago, Mercado Livre, gov.br (`gov.br`), Receita Federal (`gov.br`), Correios (`correios.com.br`), Detran (`gov.br`), Magazine Luiza (`magazineluiza.com.br`, `magalu.com`), Americanas, Shopee (`shopee.com.br`), iFood, WhatsApp (`whatsapp.com`), Serasa.

- [ ] **Step 1: Write the failing tests** (parametrizados: `url → ids esperados`)

```python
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
]
```

- [ ] **Step 2: Run** `pytest tests/test_url_estrutura.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement.** Domínio registrável com `tldextract` (lista embutida). Um host é **oficial** se for igual a um domínio de `dominios` ou terminar com `"." + domínio` (atenção: `gov.br` é sufixo público, então `detran.sp.gov.br` e `www.gov.br` precisam contar como oficiais por essa regra, e não pela comparação de domínio registrável). As `palavras` de marca devem ser específicas (`bancodobrasil`, `bancointer`, `c6bank`, e não `bb`, `inter` ou `c6`); para gov.br, a palavra é `gov.br`. Sinais:
  - `url.marca_imitada` (alta): o host (texto completo) contém uma `palavra` de marca e não é oficial.
  - `url.parecido_oficial` (alta): distância de Levenshtein ≤ 2 entre o domínio registrável e um domínio oficial, sem ser igual (implementar a função de distância no próprio módulo).
  - `url.punycode` (media): algum rótulo começa com `xn--`.
  - `url.ip` (media): o host é um endereço IP (`ipaddress`).
  - `url.encurtador` (media): domínio em `{bit.ly, tinyurl.com, cutt.ly, is.gd, t.co, rb.gy, encurtador.com.br, abre.ai, short.gy, tiny.cc}`.
  - `url.sem_https` (baixa): esquema explícito `http://`.
  - `url.tld_incomum` (baixa): sufixo em `{xyz, top, click, online, site, icu, buzz, live, info, shop, vip, cc}`.
  - `evidencia` = `desarmar_url(url)`.
- [ ] **Step 4: Run** `pytest tests/test_url_estrutura.py -v`. Expected: 9 passed.
- [ ] **Step 5: Commit** `feat: analise estrutural de URL com marcas brasileiras`

---

### Task 5: Regras de texto por tipologia de golpe

**Files:**
- Create: `motor/texto.py`, `motor/regras/tipologias.yaml`
- Test: `tests/test_texto.py`

**Interfaces:**
- Produces: `normalizar(texto: str) -> str` (minúsculas, sem acentos via NFKD, espaços colapsados) e `analisar_texto(texto: str) -> list[Sinal]`

Formato do YAML: cada regra tem `id`, `gravidade`, `titulo`, `explicacao` e `todos` (lista de grupos). A regra dispara se **cada grupo** tiver pelo menos um termo presente no texto normalizado, **casando palavra inteira** (regex `\b...\b`; assim "vaga" não casa com "devagar"). Os termos são escritos já normalizados. Regras e grupos da v1:

| id | grav. | grupos (`todos`) |
|---|---|---|
| texto.falso_parente | alta | [troquei de numero, numero novo, meu novo numero, esse e meu numero] + [pix, transferencia, emprestado, pagar, dinheiro, conta] |
| texto.falsa_central | alta | [central, seguranca, gerente, atendimento] + [compra suspeita, conta invadida, conta bloqueada, transacao nao reconhecida, cancelar] |
| texto.falsa_taxa | alta | [taxa, tarifa, imposto] + [encomenda, correios, entrega, pacote, alfandega, objeto] |
| texto.pede_codigo | alta | [codigo, senha, token] + [envie, me passa, informe, digite, confirme, manda] |
| texto.falso_advogado | alta | [advogado, processo, indenizacao, precatorio] + [taxa, custas, liberar, honorarios, deposito] |
| texto.dinheiro_facil | media | [voce ganhou, premio, valor a receber, dinheiro esquecido, beneficio liberado, restituicao, bonus] |
| texto.falso_emprego | media | [renda extra, trabalho em casa, tarefa, vaga] + [por dia, por hora, curtir, avaliar, comissao] |
| texto.urgencia | baixa | [urgente, imediatamente, ultima chance, hoje mesmo, expira, sera bloqueada, prazo final] |

`titulo` e `explicacao` em linguagem simples, sem jargão (ex.: falso_parente → "Pode ser o golpe do falso parente" / "Golpistas fingem ser um familiar com número novo e pedem dinheiro. Ligue para o número antigo da pessoa antes de qualquer coisa.").

- [ ] **Step 1: Write the failing tests**

```python
def test_falso_parente_sem_acento_e_maiusculas():
    ids = {s.id for s in analisar_texto("OI MAE, TROQUEI DE NUMERO. PODE FAZER UM PIX PRA MIM? E URGENTE")}
    assert ids == {"texto.falso_parente", "texto.urgencia"}

def test_falsa_taxa_com_acentos():
    assert "texto.falsa_taxa" in {s.id for s in analisar_texto("Sua encomenda está retida. Pague a taxa de R$ 9,90")}

def test_mensagem_normal_sem_sinais():
    assert analisar_texto("Oi, vamos almoçar amanhã às 12h?") == []

def test_grupo_unico_nao_basta():
    assert analisar_texto("Paguei a taxa do condomínio") == []

def test_normalizar():
    assert normalizar("  Você   GANHOU ") == "voce ganhou"
```

- [ ] **Step 2: Run** `pytest tests/test_texto.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement** `normalizar` e `analisar_texto` (carregar o YAML uma vez, via `importlib.resources`; `evidencia` = o primeiro termo encontrado do último grupo). Trocar a normalização provisória da Task 3 por `normalizar`.
- [ ] **Step 4: Run** `pytest -q`. Expected: tudo passando.
- [ ] **Step 5: Commit** `feat: regras de texto por tipologia de golpe brasileira`

---

### Task 6: Reputação (Safe Browsing e idade do domínio)

**Files:**
- Create: `motor/reputacao.py`
- Test: `tests/test_reputacao.py`

**Interfaces:**
- Produces:
  - `class Consultas(Protocol)`: `def urls_perigosas(self, urls: list[str]) -> set[str]` e `def idade_dominio_dias(self, dominio: str) -> int | None`
  - `class ConsultasHttp`: `__init__(self, chave_safe_browsing: str | None, cliente: httpx.Client | None = None, timeout: float = 3.0)`, que implementa `Consultas`
  - `class ConsultasVazias`: implementa `Consultas` devolvendo `set()` e `None` (usada nos testes e no corpus)
  - `analisar_reputacao(urls: list[str], consultas: Consultas) -> list[Sinal]`

- [ ] **Step 1: Write the failing tests** (com `respx`, `assert_all_mocked=True` e `assert_all_called=False`)

```python
def test_safe_browsing_marca_url(respx_mock):
    respx_mock.post(url__startswith="https://safebrowsing.googleapis.com/v4/threatMatches:find").respond(
        json={"matches": [{"threat": {"url": "http://mal.example/x"}}]})
    c = ConsultasHttp("CHAVE")
    assert c.urls_perigosas(["http://mal.example/x", "https://ok.example"]) == {"http://mal.example/x"}

def test_sinal_safe_browsing_tem_atribuicao():
    s = analisar_reputacao(["http://mal.example/x"], FakeConsultas(perigosas={"http://mal.example/x"}))
    assert s[0].id == "rep.safe_browsing" and s[0].gravidade == "alta"
    assert "possivelmente" in s[0].titulo.lower() and "Google Safe Browsing" in s[0].explicacao

def test_rdap_br_dominio_novo(respx_mock):
    respx_mock.get("https://rdap.registro.br/domain/golpe.com.br").respond(
        json={"events": [{"eventAction": "registration", "eventDate": hoje_menos(5)}]})
    assert ConsultasHttp(None).idade_dominio_dias("golpe.com.br") == 5

def test_rdap_outros_usa_rdap_org(respx_mock): ...  # rota rdap.org/domain/x.com → 400 dias

def test_dominio_novo_vira_sinal_medio():
    s = analisar_reputacao(["https://novo.com/a"], FakeConsultas(idades={"novo.com": 29}))
    assert [(x.id, x.gravidade) for x in s] == [("rep.dominio_novo", "media")]

def test_dominio_com_30_dias_nao_e_sinal():
    assert analisar_reputacao(["https://x.com"], FakeConsultas(idades={"x.com": 30})) == []

def test_sem_chave_nao_chama_safe_browsing(respx_mock):
    assert ConsultasHttp(None).urls_perigosas(["https://a.com"]) == set()

def test_timeout_e_erro_viram_ausencia(respx_mock):
    respx_mock.get(url__startswith="https://rdap.org/").mock(side_effect=httpx.ConnectTimeout)
    assert ConsultasHttp(None).idade_dominio_dias("a.com") is None

def test_nunca_acessa_url_do_usuario(respx_mock):
    # respx com assert_all_mocked: qualquer requisição a http://mal.example derruba o teste
    respx_mock.post(url__startswith="https://safebrowsing.googleapis.com").respond(json={})
    respx_mock.get(url__startswith="https://rdap.org/").respond(json={"events": []})
    analisar_reputacao(["http://mal.example/x"], ConsultasHttp("CHAVE"))
```

- [ ] **Step 2: Run** `pytest tests/test_reputacao.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement.** Safe Browsing: `POST https://safebrowsing.googleapis.com/v4/threatMatches:find?key=...` com `client={"clientId": "anti-golpe", "clientVersion": "1.0"}`, `threatTypes=[MALWARE, SOCIAL_ENGINEERING, UNWANTED_SOFTWARE, POTENTIALLY_HARMFUL_APPLICATION]`, `platformTypes=[ANY_PLATFORM]`, `threatEntryTypes=[URL]`; URLs sem esquema recebem `http://` antes do envio. RDAP: domínio registrável (tldextract) terminado em `.br` → `https://rdap.registro.br/domain/{d}`; senão `https://rdap.org/domain/{d}`, seguindo redirecionamentos só para `https://`. Idade = hoje − `eventDate` do evento `registration`. Qualquer exceção do httpx ou status ≠ 200 → `set()` / `None`. Explicação do `rep.safe_browsing` termina com "Aviso fornecido pelo Google Safe Browsing (developers.google.com/safe-browsing/v4/advisory)".
- [ ] **Step 4: Run** `pytest tests/test_reputacao.py -v`. Expected: todos passando.
- [ ] **Step 5: Commit** `feat: reputacao via Safe Browsing e idade do dominio (RDAP)`

---

### Task 7: Pontuação e orquestração `analisar()`

**Files:**
- Create: `motor/pontuacao.py`; Modify: `motor/__init__.py`
- Test: `tests/test_pontuacao.py`, `tests/test_analisar.py`

**Interfaces:**
- Consumes: todas as funções das Tasks 2 a 6
- Produces:
  - `classificar(sinais: list[Sinal], pix: list[BRCode]) -> Resultado`
  - `analisar(texto: str, consultas: Consultas | None = None) -> Resultado` (`None` → `ConsultasVazias()`)

Textos exatos dos passos:
- **ALTO:** "Não clique no link e não faça nenhum pagamento." / "Se diz ser de um banco ou empresa, ligue para o número oficial que está no cartão ou no site." / "Apague a mensagem e bloqueie o contato."
- **ATENCAO:** "Não tenha pressa: golpistas querem que você aja rápido." / "Confirme a história por outro meio, como uma ligação para a pessoa ou empresa." / "Na dúvida, peça ajuda a alguém de confiança antes de pagar."
- **NENHUM:** "Não encontramos sinais de golpe, mas isso não garante que seja seguro." / "Se envolver dinheiro, confirme com a pessoa ou empresa por outro meio."

- [ ] **Step 1: Write the failing tests**

```python
@pytest.mark.parametrize("gravs,nivel", [
    (["alta"], "Alto risco"), (["media", "media"], "Alto risco"), (["media"], "Atenção"),
    (["baixa", "baixa"], "Atenção"), ([], "Nenhum sinal encontrado")])
def test_regra_de_pontuacao(gravs, nivel):
    assert classificar([sinal(g) for g in gravs], []).nivel == nivel

def test_ordena_por_gravidade_e_remove_duplicados(): ...  # alta antes de media; mesmo (id, evidencia) aparece 1x

def test_passos_no_maximo_3():
    assert all(len(classificar([sinal(g)], []).passos) <= 3 for g in ["alta", "media", "baixa"])

def test_analisar_ponta_a_ponta_offline():
    r = analisar("Correios: sua encomenda tem uma taxa pendente. Pague em correios-taxa.xyz/pagar hoje")
    assert r.nivel == NivelRisco.ALTO
    assert {"texto.falsa_taxa", "url.marca_imitada"} <= {s.id for s in r.sinais}

def test_analisar_inclui_pix_decodificado():
    assert analisar(PIX).pix[0].nome == "Fulano de Tal"
```

- [ ] **Step 2: Run** e confirmar a falha. **Step 3: Implement** `classificar` e `analisar` (`extrair` → `analisar_texto` + `analisar_url` por URL + `analisar_pix` por código (com `[m.nome for m in carregar_marcas()]`) + `analisar_reputacao` → `classificar`; `BRCode` que não decodificar fica fora de `pix`). **Step 4: Run** `pytest -q`; tudo passando.
- [ ] **Step 5: Commit** `feat: pontuacao e funcao analisar()`

---

### Task 8: API FastAPI com limites e segurança

**Files:**
- Create: `app/__init__.py`, `app/main.py`
- Test: `tests/test_api.py`

**Interfaces:**
- Consumes: `analisar`, `Consultas`, `ConsultasHttp`
- Produces: `create_app(consultas: Consultas | None = None) -> FastAPI` (`None` → `ConsultasHttp(os.getenv("SAFE_BROWSING_API_KEY"))`); `app = create_app()` no módulo. Rotas: `GET /` (página inicial), `POST /analisar` (formulário, campo `conteudo`, devolve HTML; templates na Task 9, aqui um template mínimo), `POST /api/analisar` (JSON `{"conteudo": str}` → `{"nivel", "sinais": [...], "passos": [...], "pix": [...]}`).

- [ ] **Step 1: Write the failing tests** (com `TestClient(create_app(ConsultasVazias()))`)

```python
def test_api_ok(): assert client.post("/api/analisar", json={"conteudo": "oi"}).json()["nivel"] == "Nenhum sinal encontrado"
def test_vazio_400(): r = client.post("/api/analisar", json={"conteudo": "   "}); assert r.status_code == 400 and "erro" in r.json()
def test_acima_de_5000_413(): assert client.post("/api/analisar", json={"conteudo": "a" * 5001}).status_code == 413
def test_exatamente_5000_ok(): assert client.post("/api/analisar", json={"conteudo": "a" * 5000}).status_code == 200
def test_cabecalhos_de_seguranca():
    h = client.get("/").headers
    assert "default-src 'self'" in h["content-security-policy"]
    assert h["x-content-type-options"] == "nosniff" and h["referrer-policy"] == "no-referrer"
def test_conteudo_nao_vai_para_log(caplog):
    client.post("/api/analisar", json={"conteudo": "SEGREDO-123 troquei de numero"})
    assert "SEGREDO-123" not in caplog.text
def test_rate_limit(): ...  # 21ª requisição no mesmo minuto → 429 com mensagem em português
def test_api_externa_quebrada_nao_da_500():
    c = TestClient(create_app(ConsultasQueExplodem()))  # fake que lança RuntimeError
    assert c.post("/api/analisar", json={"conteudo": "veja itau-x.com"}).status_code == 200
```

- [ ] **Step 2: Run** e confirmar a falha.
- [ ] **Step 3: Implement.** Pydantic com `conteudo: str`; checar tamanho e vazio no handler com mensagens amigáveis ("Cole uma mensagem para verificar.", "Mensagem muito longa: cole até 5.000 caracteres."). `slowapi`: `20/minute` por IP. Middleware de cabeçalhos com CSP `default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'`. `analisar_reputacao` envolto em try/except dentro de `analisar` (sinais de reputação omitidos em caso de erro). Logging só de rota, status e duração.
- [ ] **Step 4: Run** `pytest -q`; tudo passando. **Step 5: Commit** `feat: API com limites, rate limit e cabecalhos de seguranca`

---

### Task 9: Interface acessível

**Files:**
- Create: `app/templates/base.html`, `app/templates/inicio.html`, `app/templates/resultado.html`, `app/static/estilo.css`, `app/static/app.js`
- Test: `tests/test_interface.py`, `tests/test_acessibilidade.py`

**Interfaces:**
- Consumes: rotas da Task 8; `Resultado` e `desarmar_url`

Textos fixos: título "Recebeu uma mensagem estranha?"; rótulo do campo "Cole a mensagem, o link ou o código Pix aqui"; botões "📋 Colar", "Verificar", "🔊 Ouvir", "💬 Pedir ajuda", "Verificar outra mensagem"; ícones por nível: 🛑 Alto risco / ⚠️ Atenção / ✅ Nenhum sinal encontrado; rodapé fixo: "Esta ferramenta ajuda, mas não garante. Na dúvida, fale com o seu banco pelos canais oficiais." Pix: bloco "O código diz: R$ {valor ou 'valor livre'} para {nome}, de {cidade}. Confira se o nome é o mesmo que aparece no app do seu banco antes de confirmar."

- [ ] **Step 1: Write the failing tests**

```python
def test_resultado_escapa_html_e_nao_cria_links():
    html = client.post("/analisar", data={"conteudo": '<script>x</script> veja <a href="http://a.com">a</a> itau-x.com'}).text
    assert "<script>x</script>" not in html and "&lt;script&gt;" in html
    assert 'href="http' not in html and "itau-x[.]com" in html

def test_resultado_tem_icone_texto_e_botoes():
    html = client.post("/analisar", data={"conteudo": "troquei de numero, me faz um pix"}).text
    for t in ["🛑", "Alto risco", 'id="ouvir"', 'id="pedir-ajuda"']: assert t in html

def test_css_tamanhos_minimos():
    css = Path("app/static/estilo.css").read_text()
    assert "font-size: 125%" in css and "min-height: 48px" in css

@pytest.mark.acessibilidade
def test_axe_sem_violacoes_graves(servidor_vivo, page):  # playwright + axe-playwright-python
    page.goto(servidor_vivo + "/")
    checar_axe(page)                                   # tela inicial
    page.fill("textarea", "troquei de numero, me faz um pix")
    page.click("text=Verificar")
    checar_axe(page)                                   # tela de resultado
# checar_axe: roda Axe() e falha se houver violação de impacto "serious" ou "critical"
```

- [ ] **Step 2: Run** e confirmar a falha.
- [ ] **Step 3: Implement.** HTML semântico (`main`, `label for`, `button`), foco visível, sem animação. CSS: `html { font-size: 125%; }`, botões com `min-height: 48px` e espaçamento ≥ 12px, cores com contraste AA (checar com a ferramenta do axe), layout de uma coluna. `app.js` (sem script inline, por causa da CSP): **Colar** usa `navigator.clipboard.readText()` e, se falhar, foca o campo e mostra "Toque e segure no campo e escolha Colar"; **Ouvir** usa `speechSynthesis` com `lang = "pt-BR"` lendo nível + títulos dos sinais + passos; **Pedir ajuda** abre `https://wa.me/?text=` + `encodeURIComponent("Verifiquei uma mensagem no site Anti-Golpe e o resultado foi: {nivel}. Pode me ajudar a conferir?")`, sem o texto original. Adicionar ao CI um job que instala o Chromium do playwright e roda `pytest -m acessibilidade`.
- [ ] **Step 4: Run** `pytest -q` e `pytest -m acessibilidade`; tudo passando.
- [ ] **Step 5: Verificação visual:** subir `uvicorn app.main:app`, abrir no celular (ou com a emulação de celular do navegador) e conferir as duas telas.
- [ ] **Step 6: Commit** `feat: interface acessivel para idosos`

---

### Task 10: Corpus rotulado e métricas

**Files:**
- Create: `tests/corpus/corpus.yaml`, `scripts/avaliar.py`, `tests/test_corpus.py`

**Interfaces:**
- Consumes: `analisar(texto, ConsultasVazias())`
- Produces: `avaliar(caminho: Path) -> dict` com `recall`, `taxa_alto_risco_legitimas`, `erros: list[str]`; `python scripts/avaliar.py` imprime a tabela.

Formato: `- texto: "..." / golpe: true|false / tipo: falso_parente|... / fonte: "gov.br/..."`. No mínimo **40 golpes**, cobrindo todas as tipologias da Task 5 mais links e Pix, adaptados de alertas públicos (gov.br, Febraban, bancos, notícias) **sem dados pessoais reais**, e **20 legítimas** (mensagens de família, entrega real com link oficial, cobrança legítima, código de verificação que a pessoa pediu, Pix entre amigos).

- [ ] **Step 1: Write the test**

```python
def test_metas_do_corpus():
    m = avaliar(Path("tests/corpus/corpus.yaml"))
    assert m["recall"] >= 0.85, m["erros"]
    assert m["taxa_alto_risco_legitimas"] <= 0.10, m["erros"]
```

Golpe detectado = nível diferente de "Nenhum sinal encontrado". Falso positivo = mensagem legítima classificada como "Alto risco".

- [ ] **Step 2: Run** `pytest tests/test_corpus.py -v`. Se falhar, ajustar **regras e termos nos YAML** (não o corpus) até passar. Anotar no commit o que mudou.
- [ ] **Step 3: Run** `python scripts/avaliar.py` e guardar a saída para o README.
- [ ] **Step 4: Commit** `test: corpus rotulado e metricas de deteccao`

---

### Task 11: Documentação, segurança do repositório e deploy

**Files:**
- Create: `README.md`, `SECURITY.md`, `docs/modelo-de-ameacas.md`, `Dockerfile`, `.dockerignore`

- [ ] **Step 1: `Dockerfile`** baseado em `python:3.12-slim`, rodando como usuário não-root, `uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}`. Verificar com `docker build -t anti-golpe . && docker run -p 8000:8000 anti-golpe` e `curl -s localhost:8000/api/analisar -H 'content-type: application/json' -d '{"conteudo":"oi"}'` → `"Nenhum sinal encontrado"`.
- [ ] **Step 2: `docs/modelo-de-ameacas.md`** (1 página): ativos (usuários, cota das APIs, chave), ameaças (SSRF, XSS, abuso/DoS, vazamento de mensagens, injeção de prompt futura com IA, evasão das regras) e a mitigação adotada para cada uma, apontando o arquivo.
- [ ] **Step 3: `SECURITY.md`** com como reportar falha (e-mail do autor ou GitHub Security Advisories) e o escopo.
- [ ] **Step 4: `README.md`:** resumo em inglês (3 linhas) no topo; o problema com números e fontes; GIF da demonstração; como funciona (diagrama da spec); decisões de segurança; métricas da Task 10; como rodar localmente; roadmap (v1.1 encurtadores, v2 bots + IA).
- [ ] **Step 5: Deploy** num serviço com plano gratuito que rode Docker (escolher com o autor na hora), configurar `SAFE_BROWSING_API_KEY` como segredo e colocar o link no README.
- [ ] **Step 6: Teste com pessoas idosas:** 3 pessoas com mais de 60 anos verificam 2 mensagens cada (uma golpe, uma legítima) sem ajuda. Anotar onde travaram e corrigir o que for de interface.
- [ ] **Step 7: Commit** `docs: README, modelo de ameacas, SECURITY e Dockerfile`
