# Modelo de ameaças — Anti-Golpe v1

O que estamos protegendo, de quem e como. Cada mitigação aponta para o código.

## Ativos

| Ativo | Por que importa |
|---|---|
| Mensagens coladas pelas pessoas | Podem ter nome, telefone, CPF e dados bancários (LGPD) |
| Chave da API do Google Safe Browsing | Se vazar, alguém gasta a cota ou usa em nosso nome |
| Cota das APIs externas e o próprio servidor | Abuso derruba o serviço para todo mundo |
| Confiança de quem usa | Um "pode confiar" errado leva a pessoa a pagar o golpista |

## Ameaças e mitigações

| Ameaça | Mitigação | Onde |
|---|---|---|
| **Link disfarçado** (`https://banco.com.br@golpe.com`, barra invertida) | O endereço é lido como o navegador lê; `@` ou `\` no endereço vira sinal de alto risco | `motor/url_estrutura.py` |
| **Entrada malformada que derruba o servidor** | Cada analisador trata a própria entrada; link que não pode ser lido vira sinal "formato estranho", nunca erro 500 | `motor/url_estrutura.py`, `tests/test_api.py::test_entrada_malformada_nunca_da_500` |
| **SSRF**: alguém cola um link que faz o servidor acessar a rede interna | O servidor **nunca** acessa links do usuário. Só fala com `safebrowsing.googleapis.com`, `rdap.registro.br` e `rdap.org`; o domínio vai apenas no caminho da URL. Redirecionamentos do RDAP só são seguidos para `https` (máx. 3). Um teste falha se houver requisição para outro host. | `motor/reputacao.py`, `tests/test_reputacao.py::test_nunca_acessa_url_do_usuario` |
| **XSS**: a mensagem colada contém HTML ou script | Jinja2 com escape automático; CSP `script-src 'self'` sem script inline; links exibidos "desarmados" (`hxxps://exemplo[.]com`) e nunca clicáveis | `app/templates/`, `app/main.py`, `motor/sinais.py::desarmar_url`, `tests/test_interface.py` |
| **Clickjacking** | `frame-ancestors 'none'` | `app/main.py` |
| **Vazamento das mensagens** | Nada é salvo. O log tem só método, rota, status e tempo. Os loggers do `httpx`/`httpcore` (que registrariam a URL com a chave e o domínio colado) ficam em `WARNING`. | `app/main.py`, `tests/test_api.py::test_conteudo_e_chave_nao_vao_para_log` |
| **Vazamento da chave** | Só em variável de ambiente (`SAFE_BROWSING_API_KEY`), nunca no código nem no log | `app/main.py`, `.gitignore` |
| **Abuso / negação de serviço** | Limite de 20 análises por minuto por IP; entrada de no máximo 5.000 caracteres e 10 links; consultas externas em paralelo com prazo total de 4 s (o que não responder a tempo é ignorado) | `app/main.py`, `motor/extrator.py`, `motor/reputacao.py` |
| **Serviço externo fora do ar** | Falha de consulta vira "sinal omitido", nunca erro 500 | `motor/__init__.py`, `tests/test_api.py::test_api_externa_quebrada_nao_da_500` |
| **Falsa sensação de segurança** | Nunca dizemos "seguro". O nível mais baixo é "Nenhum sinal encontrado", sempre com aviso. O nome dentro do Pix é tratado como **declarado**, não verificado: a pessoa é orientada a conferir no app do banco. Dados de Pix com CRC inválido não são exibidos. | `motor/pontuacao.py`, `app/templates/resultado.html`, `motor/__init__.py` |
| **Evasão das regras** (golpe reescrito, golpe novo) | Limitação conhecida: as regras pegam padrões conhecidos. Mitigado em parte pelas listas externas (Safe Browsing, idade do domínio) e pelo corpus de testes, que mede regressões. | `motor/regras/`, `tests/corpus/` |
| **Injeção de prompt** (futuro, quando houver IA) | Ainda não se aplica: a v1 não usa IA. Na v2, a IA será só uma segunda opinião, com a mensagem tratada como dado e nunca como instrução. | — |

## Riscos aceitos

- **IP de quem acessa atrás de proxy**: o limite de uso é por IP. O container só confia no cabeçalho `X-Forwarded-For` vindo dos IPs listados em `FORWARDED_ALLOW_IPS` (padrão: `127.0.0.1`). No deploy, configure com o IP ou a faixa do proxy da hospedagem, **nunca `*`**: como a maioria dos proxies acrescenta ao cabeçalho em vez de substituí-lo, confiar em todos deixaria qualquer pessoa inventar o próprio IP e driblar o limite.
- **Limite de uso em memória**: com mais de uma instância, cada uma conta separado. Aceitável para a v1.
