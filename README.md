# HelpDesk TI · versão em microsserviços

> **Vídeo de demonstração:** [COLE AQUI O LINK DO VÍDEO](https://youtu.be/)

Sistema de chamados de TI feito em **Python + FastAPI**. A versão original era um **monólito**
(uma aplicação, um banco e uma implantação). Esta versão separa o sistema em **microsserviços**,
com as mesmas funcionalidades e a mesma segurança (veja o desafio em [DESAFIO.md](DESAFIO.md)).

## Arquitetura

```mermaid
flowchart TB
    Tela["Tela do HelpDesk (navegador)"] -->|"porta 8000"| Gateway
    subgraph Docker["Docker Compose (rede interna)"]
        Gateway["API Gateway<br>serve a tela e encaminha as rotas"]
        SU["Serviço de Usuários<br>login e cadastro"]
        SI["Serviço de Inventário<br>equipamentos"]
        SC["Serviço de Chamados<br>chamados, comentários e notificações"]
        BU[("banco_usuarios")]
        BI[("banco_inventario")]
        BC[("banco_chamados")]
        Seg[["segredo<br>(JWT compartilhado)"]]
        Gateway -->|"/auth e /usuarios"| SU
        Gateway -->|"/ativos"| SI
        Gateway -->|"/chamados e /notificacoes"| SC
        SC -->|"HTTP GET /usuarios/id<br>timeout 3 s + token"| SU
        SC -->|"HTTP GET /ativos/id<br>timeout 3 s + token"| SI
        SU --> BU
        SI --> BI
        SC --> BC
        Seg -.->|"somente leitura"| SU
        Seg -.-> SI
        Seg -.-> SC
    end
```

| Contêiner | O que faz | Banco | Porta para fora |
|---|---|---|---|
| `gateway` | Único ponto de entrada. Serve a tela, encaminha cada rota para o serviço certo, mostra a saúde de todos e tem um disjuntor (circuit breaker) para serviços fora do ar. | não tem | **8000** |
| `usuarios` | Login (único lugar que cria tokens) e cadastro de usuários. | `banco_usuarios` | nenhuma |
| `inventario` | Cadastro de equipamentos. Não depende de ninguém. | `banco_inventario` | nenhuma |
| `chamados` | Chamados, comentários, SLA, painel e notificações. Confere técnico e equipamento por HTTP. | `banco_chamados` | nenhuma |
| `segredo` | Roda uma vez e termina: cria o segredo dos tokens, se o `.env` não definir um. | volume `segredo` | nenhuma |

### Como um chamado é aberto

```mermaid
sequenceDiagram
    participant T as Tela
    participant G as Gateway
    participant C as Chamados
    participant I as Inventário
    T->>G: POST /chamados (token)
    G->>C: POST /chamados (repassa o token)
    C->>C: confere o token
    C->>I: GET /ativos/1 (repassa o token, timeout 3 s)
    I->>I: confere o token
    alt Inventário no ar
        I-->>C: 200 equipamento
        C->>C: grava no banco_chamados + notificação
        C-->>T: 201 chamado aberto
    else Inventário fora do ar ou lento
        C-->>T: 503 "O serviço de Inventário está fora do ar"
    end
```

## Como rodar

**Com Docker** (um comando sobe tudo, sem ajuste manual):

```bash
docker compose up --build
```

Depois abra:

- Tela do HelpDesk: http://localhost:8000
- Saúde dos serviços: http://localhost:8000/saude
- Documentação da API (junta a de todos os serviços): http://localhost:8000/docs

Comandos úteis:

```bash
docker compose ps                        # todos os contêineres e o estado de cada um
docker compose stop inventario           # derruba só o Inventário (o resto continua)
docker compose start inventario          # sobe de novo
docker volume ls                         # um volume (banco) por serviço
docker compose exec usuarios ls -l /dados   # o arquivo do banco de um serviço
docker compose down                      # para tudo (os dados ficam nos volumes)
docker compose down --volumes            # para tudo e apaga os bancos
```

**Sem Docker** (Python 3.12 ou mais novo, um terminal para cada serviço, no PowerShell):

```powershell
pip install -r usuarios/requirements.txt -r chamados/requirements.txt -r gateway/requirements.txt
$env:JWT_SEGREDO = "o-mesmo-segredo-em-todos-os-terminais-123456"   # em todos os terminais
$env:PYTHONPATH = ".;.."                                             # em todos os terminais
cd usuarios;   uvicorn app.main:app --port 8001
cd inventario; uvicorn app.main:app --port 8002
cd chamados;   uvicorn app.main:app --port 8003
cd gateway;    uvicorn app.main:app --port 8000
```

### Configuração

O `.env` é **opcional**. Para mudar algo, copie `.env.example` para `.env` e ajuste.
Em produção, defina `JWT_SEGREDO` (pelo menos 32 caracteres aleatórios), `DADOS_EXEMPLO=0` e `DOCS=0`.
O `.env` nunca vai para o GitHub (está no `.gitignore`).

### Contas de acesso

Todos usam a senha **`Helpdesk2026`** (dados de exemplo, só para aula).

| E-mail | Perfil | O que pode fazer |
|---|---|---|
| `admin@empresa.com` | Administrador | Tudo, inclusive cadastrar usuários |
| `carla@empresa.com` | Técnica | Ver todos os chamados, atribuir, resolver e cadastrar equipamentos |
| `diego@empresa.com` | Técnico | O mesmo que a Carla |
| `ana@empresa.com` | Solicitante | Abrir chamados e ver só os próprios |
| `bruno@empresa.com` | Solicitante | O mesmo que a Ana |

## Testes

Cada serviço tem os próprios testes (83 no total), incluindo os **testes de segurança** adaptados a cada um.
Os testes do serviço de Chamados simulam os outros serviços, inclusive fora do ar e lentos.

```bash
pip install -r requirements-dev.txt -r chamados/requirements.txt
cd chamados
pytest -q
```

Há também um **teste de ponta a ponta**, que usa o sistema inteiro pelo gateway:

```bash
python testes_integracao/teste_ponta_a_ponta.py                    # fluxo completo e segurança
docker compose stop inventario
python testes_integracao/teste_ponta_a_ponta.py --inventario-fora  # falha de um serviço
```

No **GitHub Actions**, a cada envio: os testes de cada serviço rodam separados, o `pip-audit` confere as
dependências, e um job sobe tudo com `docker compose`, faz o fluxo completo, derruba o Inventário e confere o 503.

## Decisões que tomei

| Decisão | Por quê | O que custa |
|---|---|---|
| **Um banco SQLite por serviço**, cada um no seu volume | Mostra a separação de forma simples; nenhum serviço enxerga o banco do outro. | Em produção, o ideal é um PostgreSQL por serviço. |
| **Sem chaves estrangeiras entre serviços.** `chamados` guarda só o id do usuário e do equipamento | Cada banco é de um serviço só. | Quem garante que o id existe é o serviço, por HTTP, na hora de abrir ou atribuir. |
| **O token leva o id e o perfil.** Cada serviço confere a assinatura e usa esses dados | Não precisa perguntar ao serviço de Usuários a cada requisição (menos rede, menos dependência). | Um usuário desativado continua entrando até o token vencer (60 min). `/auth/eu` confere no banco. |
| **Todo serviço confere o token**, mesmo atrás do gateway | Não confiar só na rede: se alguém chegar a um serviço por dentro, ainda precisa de token válido. | O segredo precisa ser o mesmo em todos os serviços. |
| **Contêiner `segredo`** cria um segredo aleatório num volume, lido pelos serviços | `docker compose up --build` funciona sem criar `.env` e sem segredo no código. | Em produção, defina `JWT_SEGREDO` no `.env`. |
| **Biblioteca `comum/`** (token, permissões, erros e cabeçalhos), copiada para dentro de cada imagem | A segurança é igual em todos os serviços, sem repetir código. | Uma mudança em `comum/` exige publicar de novo os serviços. |
| **Timeout de 3 s** nas chamadas entre serviços, com erro **503** | Se um serviço cair, o outro responde rápido com uma mensagem clara em vez de travar. | O gateway espera 5 s, mais que os serviços, para a mensagem do Chamados chegar até a tela. |
| **Disjuntor (circuit breaker) no gateway** | Depois que um serviço falha, o gateway responde 503 na hora por 5 s, sem esperar, e depois tenta de novo. Também impede que tentativas presas atrasem os outros serviços. | Por até alguns segundos depois de voltar, o serviço ainda aparece como fora do ar. |
| **Tempo de conexão de 1 s** no gateway (a resposta pode levar até 5 s) e loop `asyncio` | Conectar na rede interna leva milissegundos; com o serviço parado, o gateway desiste em 1 s. No `uvloop`, as procuras de nome ficavam em fila, e um serviço parado atrasava os pedidos para os outros (medido nos testes). | — |
| **Fuso de Brasília (`TZ`) nos contêineres** | Sem isso, o Docker usa UTC e o prazo do SLA aparecia 3 horas adiantado. | Para outro fuso, troque no `.env`. |
| **Tela com tema claro/escuro e situação dos serviços ao vivo** | O topo mostra, a cada 5 s, quais serviços estão no ar (pelo `/saude`); o tema escolhido fica salvo no navegador. | — |
| **Gateway em FastAPI + httpx**, que não conhece o segredo | Pequeno, fácil de ler e já serve a tela. Mesmo que seja invadido, não consegue criar tokens. | Mais um contêiner para manter. |
| **Rede interna (`internal: true`)** | Os serviços não têm porta publicada nem acesso à internet; só o gateway fica nas duas redes. | Para depurar um serviço, é preciso entrar pelo gateway ou pelo `docker compose exec`. |
| **O gateway sempre troca o `X-Forwarded-For`** | O limite de tentativas de login continua contando pelo endereço real de quem acessa, que o cliente não consegue falsificar. | — |
| **Notificações ficaram dentro do serviço de Chamados** | Só os chamados geram avisos; manter junto deixou a solução simples. | Não fiz o bônus da fila de eventos (Redis/RabbitMQ). |
| **Dados de exemplo com ids combinados** (Ana é 2, Carla é 4, computador é 1...) | Cada serviço cria os seus dados ao subir, sem depender dos outros estarem no ar. | Os ids precisam ser os mesmos nos três `dados_exemplo.py`. |

## O que mudou em relação ao monólito

**Ficou melhor**

- Cada serviço é publicado, reiniciado e escalado sozinho, e pode ter um time próprio.
- Uma falha fica isolada: com o Inventário fora, login, usuários, lista de chamados, painel e
  chamados sem equipamento continuam funcionando.
- Cada serviço só tem o código e as dependências de que precisa (o gateway nem tem banco nem PyJWT).
- A tela mostra ao vivo quais serviços estão no ar, e o gateway responde na hora quando um deles cai (disjuntor).

**Ficou mais difícil**

- Agora existe **a rede no meio**: uma chamada de função virou uma requisição HTTP que pode demorar ou falhar.
  Por isso há timeout e tratamento de erro.
- Não há mais transação nem chave estrangeira entre os bancos; a consistência é conferida pelo serviço.
- Mais peças para subir, monitorar e testar (cinco contêineres em vez de um).
- O segredo dos tokens precisa ser compartilhado entre os serviços.

## Rotas

Todas passam pelo gateway (porta 8000) e exigem login, exceto `/auth/login`, `/saude` e a tela.

| Método | Rota | Serviço | Quem pode |
|---|---|---|---|
| POST | `/auth/login` | Usuários | Todos |
| GET | `/auth/eu` | Usuários | Logado |
| POST / GET | `/usuarios` | Usuários | Admin / logado (sem e-mail) |
| GET | `/usuarios/{id}` | Usuários | Logado (usada pelo Chamados) |
| POST / GET | `/ativos` | Inventário | Técnico e admin / logado |
| GET | `/ativos/{id}` | Inventário | Logado (usada pelo Chamados) |
| POST / GET | `/chamados` | Chamados | Logado (solicitante vê só os seus) |
| GET | `/chamados/painel` | Chamados | Logado |
| PATCH | `/chamados/{id}/atribuir` | Chamados | Técnico e admin |
| PATCH | `/chamados/{id}/status` | Chamados | Técnico e admin (solicitante: fechar ou reabrir) |
| POST | `/chamados/{id}/comentarios` | Chamados | Envolvidos |
| GET | `/notificacoes` | Chamados | Logado (só as próprias) |
| GET | `/saude` | Gateway (e cada serviço) | Todos |

## Estrutura

```
comum/                  # biblioteca comum: token, permissões, erros e cabeçalhos de segurança
usuarios/               # serviço de Usuários: app/, tests/, Dockerfile, requirements.txt
inventario/             # serviço de Inventário
chamados/               # serviço de Chamados (app/clientes.py faz as chamadas HTTP)
gateway/                # API Gateway (app/web/ tem a tela)
testes_integracao/      # teste de ponta a ponta pelo gateway
docker-compose.yml      # sobe tudo: 4 serviços, segredo, volumes e redes
```

## Segurança

Veja o que está protegido em [SECURITY.md](SECURITY.md).
