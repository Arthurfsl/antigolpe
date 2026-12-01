# "É Golpe?" — Verificador de golpes digitais para brasileiros

**Documento de projeto (design) — v1**
Data: 01/12/2026 · Status: aguardando aprovação
Nome do projeto: provisório

---

## 1. Por que este projeto existe

O Brasil registrou cerca de 34 bilhões de tentativas de golpe digital em 12 meses (GASA, *O Estado dos Golpes no Brasil 2026*). Os golpes chegam principalmente pelo WhatsApp, usam o Pix como meio de pagamento e **seguem padrões previsíveis** (Observatório Lupa, *A Jornada dos Golpes*, 2026): promessa de dinheiro fácil, falso parente, falsa central de atendimento, falsa taxa de entrega etc.

O objetivo é dar a qualquer pessoa uma forma rápida de perguntar **"isso é golpe?"** antes de clicar ou pagar, com uma resposta que **explica o porquê** em linguagem simples.

**Objetivo pessoal (do autor):** é um projeto de portfólio para entrar na área de programação com foco em **cibersegurança defensiva**. Ele precisa mostrar Python, APIs, testes, segurança de aplicação e uso responsável de dados de ameaças, e precisa ser explicável numa entrevista.

## 2. O que já existe e onde está a brecha

| Ferramenta | O que faz | Limitação para o Brasil |
|---|---|---|
| Verificadores de link (Avast, Bitdefender, ESET, Malwarebytes, NordVPN) | Checam reputação de URL | Focados em link; o verificador de **texto** da NordVPN só funciona em inglês |
| Norton Genie, Bitdefender Scamio | IA conversacional que analisa mensagem, print ou link | Genéricos, sem conhecimento de Pix nem dos golpes típicos do Brasil; caixa-preta |
| WhatsApp Scam Alert (beta, 2026) | IA no aparelho que avisa sobre mensagens de desconhecidos | Ainda em teste limitado; só dentro do WhatsApp; não explica sinais em detalhe |

**Brecha que vamos ocupar:** ser **feito para o Brasil** e **transparente**.
1. **Cruzar o Pix Copia e Cola com a mensagem**: decodificar o código e apontar incoerências (mensagem "dos Correios" com chave CPF de pessoa física, nome que não bate com a empresa citada, código adulterado). O app do banco já mostra o titular, mas não diz se aquilo combina com a história que o golpista contou.
2. **Reconhecer as tipologias de golpe brasileiras**, usando como base a *Cartilha de Tipologia de Fraudes e Golpes* do Ministério da Justiça (falso parente, falsa central, falsa taxa/Correios, falso advogado, falso emprego, falsa promoção/benefício…).
3. **Detectar imitação de marcas brasileiras** em links (bancos, gov.br, Correios, varejistas).
4. **Explicar cada sinal** encontrado, sem dar só uma nota.

## 3. Metas, não-metas e anti-metas

**Metas da v1**
- A pessoa cola **uma mensagem** (texto com ou sem link), **um link** ou **um Pix Copia e Cola** e recebe:
  - um nível de risco: **Alto risco**, **Atenção** ou **Nenhum sinal encontrado**;
  - a lista de sinais encontrados, cada um com uma explicação curta;
  - o que fazer agora (ex.: "ligue para o número antigo da pessoa", "não pague").
- Funciona no celular (a página precisa ser responsiva).
- Está no ar com link público, tem README forte e testes automatizados.

**Não-metas (ficam para depois)**
- Bot de WhatsApp ou Telegram (v2, reaproveitando o mesmo motor).
- Ler prints/imagens (OCR).
- Seguir links encurtados até o destino final (v2, com proteção contra SSRF; ver §7).
- Contas de usuário, histórico, painel administrativo.
- IA generativa como juiz principal (ver §5).

**Anti-metas (o que faria o projeto fracassar mesmo funcionando)**
- **Dizer que algo é "seguro".** A ferramenta nunca garante segurança. O nível mais baixo é "Nenhum sinal encontrado", sempre com o aviso de que golpes novos podem passar.
- **Guardar as mensagens das pessoas.** Mensagens podem conter dados pessoais (LGPD). Por padrão, nada é armazenado nem registrado em log.
- **Abrir o link suspeito no servidor** de forma ingênua, o que transformaria o app em vetor de ataque (SSRF).
- **Virar caixa-preta.** Todo veredito precisa vir com os motivos.

## 4. Abordagens consideradas

| Abordagem | Como funciona | Prós | Contras |
|---|---|---|---|
| **A. Só IA (LLM)** | Manda a mensagem para um modelo de linguagem e devolve a resposta | Rápido de fazer; lida com texto livre | Custo por uso; resultado não determinístico e difícil de testar; estudos mostram que pode ser enganado por **injeção de prompt** dentro da própria mensagem e por golpes reescritos; parece "wrapper de ChatGPT" no portfólio |
| **B. Regras + reputação (motor explicável)** | Regras para padrões de texto, análise estrutural de URL, consultas a bases de ameaças, decodificação do Pix | Determinístico, testável, gratuito, explicável, mostra conhecimento de segurança | Regras exigem curadoria; pode deixar passar golpes muito novos |
| **C. Modelo de ML treinado** | Classificador treinado em base rotulada | Bom exercício de ciência de dados | Não há base pública grande de mensagens de golpe em português; sem dados bons, o modelo fica ruim |

**Escolha: B agora, com espaço para A como "segunda opinião" depois.** O motor explicável é o coração e o que mais demonstra competência em segurança. A IA entra numa versão futura como sinal **adicional**, nunca como juiz único, e com a mensagem tratada como dado não confiável. *(Decisão do Claude; o autor delegou as escolhas técnicas.)*

## 5. Como funciona (arquitetura)

```
 Usuário cola texto / link / Pix
            │
            ▼
   ┌──────────────────┐
   │  API (FastAPI)   │  POST /api/analisar  (limite de tamanho, rate limit, sem logs do conteúdo)
   └────────┬─────────┘
            ▼
   ┌──────────────────┐   extrai: URLs, código Pix, telefones, valores
   │   Extrator       │
   └────────┬─────────┘
            ▼
   ┌───────────────────────────────────────────────────────────┐
   │ Analisadores (cada um devolve uma lista de "Sinais")     │
   │  1. Texto: tipologias de golpe BR (regras + palavras-chave)│
   │  2. URL estrutural: encurtador, IP no endereço, punycode,  │
   │     marca imitada ("itau-seguro.xyz"), subdomínio enganoso,│
   │     TLD incomum, http sem s                                │
   │  3. URL reputação: Google Safe Browsing (Lookup API v4),   │
   │     idade do domínio via RDAP (registro.br / rdap.org)     │
   │  4. Pix: decodifica BR Code (EMV), valida CRC16, mostra    │
   │     recebedor/cidade/valor, aponta incoerências            │
   └────────┬──────────────────────────────────────────────────┘
            ▼
   ┌──────────────────┐   soma pesos dos sinais → nível de risco
   │   Pontuação      │   + "o que fazer agora"
   └────────┬─────────┘
            ▼
     Página de resultado (HTML simples, responsiva)
```

**Modelo de "Sinal"** (o contrato central entre as partes):
`{ id, categoria, gravidade (alta|media|baixa), titulo, explicacao, evidencia }`

Exemplo: `{ id: "url.marca_imitada", gravidade: "alta", titulo: "Link imita o site do Itaú", explicacao: "O endereço contém 'itau' mas não é um domínio oficial do banco.", evidencia: "itau-atualizacao.com" }`

**Pontuação (proposta inicial, a calibrar com o corpus de testes):**
- qualquer sinal de gravidade **alta** (ex.: Safe Browsing marcou, marca imitada, pedido de código/senha) → **Alto risco**;
- dois ou mais sinais **médios** → **Alto risco**; um médio → **Atenção**;
- só sinais **baixos** → **Atenção**; nenhum sinal → **Nenhum sinal encontrado**.

### Detalhes por analisador

**Texto (tipologias BR).** Regras escritas à mão por tipologia, com palavras-chave e combinações. Exemplo: "troquei de número" + pedido de dinheiro → *falso parente*. "Taxa" + "encomenda/Correios" + link → *falsa taxa*. Também sinais genéricos: urgência ("hoje", "bloqueada", "última chance"), pedido de código de verificação, promessa de dinheiro/benefício. As regras ficam num arquivo de dados (YAML), separado do código, para ser fácil de revisar e ampliar.

**URL estrutural.** Análise do texto do link, **sem acessá-lo**: domínio registrável (via lista de sufixos públicos), punycode/homóglifos, distância de edição para uma lista de domínios oficiais de marcas brasileiras, marca no subdomínio de outro domínio, encurtadores conhecidos ("o destino está escondido"), IP no lugar do domínio, TLDs com histórico de abuso.

**URL reputação.**
- *Google Safe Browsing Lookup API v4*: gratuita para uso **não comercial**. Exige linguagem qualificada nos avisos ("possivelmente", "suspeito") e atribuição ao Google. A chave fica só no servidor.
- *RDAP*: data de criação do domínio (`rdap.registro.br` para .br; `rdap.org` para os demais). Domínio com menos de 30 dias vira sinal médio. Consulta com timeout curto; se falhar, o sinal é simplesmente omitido.
- *(Opcional)* URLhaus (abuse.ch): foca em links que distribuem **malware**, não em phishing; exige uma Auth-Key gratuita. Entra se sobrar tempo.

**Pix Copia e Cola.** Parser do formato TLV do BR Code (padrão EMV, Manual do BR Code do Banco Central): extrai chave (tag 26/01), valor (54), nome do recebedor (59), cidade (60) e valida o CRC16 (CCITT-FALSE, tag 63). Mostra "O código diz: R$ X para NOME, de CIDADE". **Atenção:** o nome dentro do código é digitado por quem gerou o Pix e **pode ser falso**. Quem confirma o titular real da conta é o app do banco, na tela de confirmação. Por isso o app nunca apresenta esse nome como verificado: ele usa o nome para cruzar com a mensagem e orienta a pessoa a comparar com o nome que o banco mostra antes de confirmar. Sinais: CRC inválido (código adulterado ou cortado); chave do tipo CPF (11 dígitos, pessoa física) quando a mensagem diz ser de empresa ou órgão; nome do recebedor que não bate com a empresa citada na mensagem; QR dinâmico com URL de cobrança (mostra o domínio do PSP). **Sem nenhuma chamada externa.**

## 6. Tecnologia (decisões do Claude)

- **Python 3.12 + FastAPI**: Python é a linguagem mais usada em segurança; FastAPI gera documentação da API automaticamente.
- **Motor como pacote Python puro** (`motor/`), sem depender do FastAPI, para poder ser reaproveitado no bot da v2 e testado isoladamente.
- **Frontend**: HTML + CSS + um pouco de JavaScript, servido pelo próprio FastAPI (templates Jinja2). Mantém o foco em Python e segurança.
- **Testes**: pytest, com **corpus rotulado** de ~60 exemplos (golpes reais públicos e mensagens legítimas) e um script que calcula precisão e recall do motor. É a "nota" do detector e um ótimo ponto de entrevista.
- **Qualidade e segurança no repositório**: GitHub Actions rodando testes, `ruff` (estilo) e `bandit` (análise de segurança do código); Dependabot; `SECURITY.md`; documento de **modelo de ameaças** curto.
- **Deploy**: um serviço com plano gratuito que rode container Python (escolhido na etapa de deploy, porque as ofertas gratuitas mudam com frequência).
- **Segredos** (chave do Safe Browsing) em variável de ambiente, nunca no código.

## 6.1 Experiência pensada para pessoas idosas

Idosos estão entre os alvos mais atingidos por golpes, então o site precisa funcionar bem para quem tem pouca familiaridade com tecnologia, enxerga menos ou tem menos firmeza nas mãos. Isso vale para todo mundo e passa a ser **requisito da v1**.

- **Uma tela, uma tarefa.** A página inicial tem só uma pergunta grande ("Recebeu uma mensagem estranha? Cole aqui"), uma caixa de texto e um botão. Sem menus nem abas.
- **Botão "Colar"** que cola o conteúdo da área de transferência com um toque (com alternativa manual caso o navegador bloqueie).
- **Letras grandes** (texto base de 20px ou mais), **alto contraste** (no mínimo WCAG 2.2 AA, mirando AAA nos textos principais) e **botões grandes** (área de toque de 48px ou mais, bem espaçados).
- **Resultado que não depende só de cor:** ícone + cor + frase curta. Exemplo: "🛑 ALTO RISCO — Não pague e não clique."
- **Linguagem do dia a dia**, sem termos técnicos ("link falso imitando o banco", e nunca "typosquatting"). Frases curtas, voz ativa.
- **"O que fazer agora" em passos numerados e grandes**, com no máximo 3 passos.
- **Ouvir o resultado:** botão "🔊 Ouvir" que lê a resposta em voz alta, usando o recurso de voz do próprio navegador (gratuito, sem servidor).
- **Pedir ajuda a alguém de confiança:** botão que abre o WhatsApp com um resumo pronto para mandar a um familiar ("Analisei esta mensagem no É Golpe? e deu ALTO RISCO. Pode me ajudar?"). O resumo não inclui o texto original, por privacidade.
- **Acessível por teclado e leitor de tela** (HTML semântico, rótulos, foco visível), sem animações que distraiam.
- **Teste com pessoas reais:** antes de considerar a v1 pronta, pelo menos 3 pessoas com mais de 60 anos usam o site sem ajuda, e o que travar vira correção.

## 7. Segurança e privacidade do próprio app

- **Sem SSRF na v1**: o servidor **não acessa** os links que o usuário cola. Só consulta APIs fixas e conhecidas (Safe Browsing, RDAP). Seguir encurtadores fica para a v2, com validação de IP a cada redirecionamento, bloqueio de faixas privadas/link-local, timeout e limite de tamanho (OWASP SSRF Prevention Cheat Sheet).
- **Entrada limitada**: no máximo 5.000 caracteres e até 10 links por análise.
- **Rate limit por IP** para proteger a cota das APIs.
- **Sem armazenamento**: o conteúdo não é salvo nem registrado em logs; logs só com metadados (tempo de resposta, quais analisadores rodaram).
- **Saída segura**: todo texto do usuário é escapado no HTML (evitar XSS). Links aparecem "desarmados" (`hxxps://exemplo[.]com`) e nunca clicáveis.
- **Cabeçalhos de segurança**: CSP, `X-Content-Type-Options`, `Referrer-Policy`.
- **Aviso permanente** na página: a ferramenta ajuda, mas não garante; em caso de dúvida, falar com o banco pelos canais oficiais.

## 8. Critérios de pronto da v1

1. Os três tipos de entrada (mensagem, link, Pix) funcionam pela página e pela API.
2. O corpus rotulado roda no CI. Meta inicial: **recall ≥ 85%** nos golpes do corpus e **no máximo 10% de falsos positivos** nas mensagens legítimas. Os números reais vão para o README, sejam quais forem.
3. Testes do parser Pix cobrem o exemplo oficial do manual do BC, CRC inválido e campos ausentes.
4. Nenhuma requisição de rede do servidor vai para um link fornecido pelo usuário (coberto por teste).
5. Passa nos critérios da §6.1: verificação automática de acessibilidade (axe/Lighthouse) sem erros graves e teste com 3 pessoas idosas concluído.
6. O app está no ar e o README tem: demonstração (GIF), arquitetura, decisões de segurança, métricas e próximos passos.

## 9. Roteiro depois da v1

- **v1.1**: seguir encurtadores com proteção contra SSRF.
- **v2**: bot de Telegram (API gratuita), depois WhatsApp; IA como "segunda opinião" explicativa, com defesa contra injeção de prompt e comparação de métricas com e sem IA.
- **v3**: leitura de prints (OCR); comunidade reportando golpes novos.

## 10. O que fica a critério de quem constrói

- Pesos exatos da pontuação (calibrar com o corpus).
- Lista inicial de marcas e domínios oficiais (começar com ~20: grandes bancos, gov.br, Correios, Receita, principais varejistas e apps de entrega).
- Visual da página (simples, claro, acessível).
- Nome definitivo do projeto.

**Decisões já tomadas pelo Claude (revisar ao ler):** repositório público (é portfólio); README em português com um resumo em inglês no topo; corpus de testes montado a partir de alertas públicos (gov.br, bancos, notícias), sem dados pessoais; limites de 5.000 caracteres e 10 links; domínio com menos de 30 dias = sinal médio; metas de recall de 85% e falsos positivos de até 10%.

## Fontes consultadas

- GASA, *O Estado dos Golpes no Brasil 2026* (via Estado de Minas, Canaltech, Sicoob)
- Observatório Lupa, *A Jornada dos Golpes* 2ª ed. (via Finsiders, Money Times, ASA)
- Ministério da Justiça, *Cartilha de Tipologia de Fraudes e Golpes* (Aliança Nacional de Combate a Fraudes Bancárias Digitais)
- Banco Central do Brasil, *Manual do BR Code*
- Google, Safe Browsing API v4: termos e limites de uso
- abuse.ch, documentação da API URLhaus
- Registro.br, RDAP (`rdap.registro.br`)
- OWASP, *Server-Side Request Forgery Prevention Cheat Sheet*
- arXiv 2602.05484, *Clouding the Mirror* (injeção de prompt contra detecção de phishing com LLM); arXiv 2412.00621 (LLMs e golpes adversariais)
- Páginas de Bitdefender Scamio, Norton Genie, NordVPN, Malwarebytes; notícias sobre o WhatsApp Scam Alert (Canaltech, Tecnoblog)
