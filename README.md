# HelpDesk TI · versão em microsserviços

> **Vídeo de demonstração:** [assistir no Google Drive](https://drive.google.com/drive/folders/14aCUSU7-4gZy0rjMGIwXX-_DyLHTU1Qi?usp=sharing)

Sistema de chamados de TI feito em **Python + FastAPI**, **PostgreSQL**, **Redis** e **Nginx**. A versão original era um **monólito**
(uma aplicação, um banco e uma implantação). Esta versão separa o sistema em **microsserviços**,
com as mesmas funcionalidades e a mesma segurança (veja o desafio em [DESAFIO.md](DESAFIO.md)).

## Arquitetura

```mermaid
flowchart TB
    Navegador["Navegador"] -->|"porta 8000"| Gateway
    subgraph Docker["Docker Compose (rede interna)"]
        Gateway["API Gateway<br>única porta exposta"]
        Tela["Tela (frontend)<br>Nginx com HTML, CSS e JS"]
        SU["Serviço de Usuários<br>login e cadastro"]
        SI["Serviço de Inventário<br>equipamentos"]
        SC["Serviço de Chamados<br>chamados e comentários"]
        SN["Serviço de Notificações<br>avisos"]
        Fila[["fila (Redis Streams)<br>eventos dos chamados"]]
        BU[("banco-usuarios<br>PostgreSQL")]
        BI[("banco-inventario<br>PostgreSQL")]
        BC[("banco-chamados<br>PostgreSQL")]
        BN[("banco-notificacoes<br>PostgreSQL")]
        Gateway -->|"/ , app.js, estilo.css"| Tela
        Gateway -->|"/auth e /usuarios"| SU
        Gateway -->|"/ativos"| SI
        Gateway -->|"/chamados"| SC
        Gateway -->|"/notificacoes"| SN
        SC -->|"HTTP GET /usuarios/id<br>timeout 3 s + token"| SU
        SC -->|"HTTP GET /ativos/id<br>timeout 3 s + token"| SI
        SC -.->|"publica ChamadoAberto,<br>ChamadoAtribuido e ChamadoResolvido"| Fila
        Fila -.->|"lê, grava o aviso e confirma"| SN
        SU --> BU
        SI --> BI
        SC --> BC
        SN --> BN
    end
```

Cada camada roda no seu próprio contêiner: **tela (front-end) → gateway → serviços (back-end) → bancos**.

| Contêiner | O que faz | Porta para fora |
|---|---|---|
| `gateway` | Único ponto de entrada. Encaminha as rotas de API para os serviços e o resto para a tela, mostra a saúde de todos e tem um disjuntor (circuit breaker) para serviços fora do ar. Não recebe nenhum segredo. | **8000** |
| `frontend` | A tela: HTML, CSS e JavaScript servidos por um Nginx sem root. | nenhuma |
| `usuarios` | Login (único lugar que cria tokens), cadastro e troca de senha. | nenhuma |
| `inventario` | Cadastro de equipamentos. Não depende de ninguém. | nenhuma |
| `chamados` | Chamados, comentários, SLA e painel. Confere técnico e equipamento por HTTP e publica os eventos na fila. | nenhuma |
| `notificacoes` | Lê os eventos da fila e grava os avisos de cada pessoa. Ninguém chama este serviço para avisar: ele lê a fila no tempo dele. | nenhuma |
| `fila` | Redis com a fila de eventos (Redis Streams). Guarda os eventos até o serviço de Notificações ler e confirmar. | nenhuma |
| `banco-usuarios`, `banco-inventario`, `banco-chamados`, `banco-notificacoes` | Um PostgreSQL para cada serviço, cada um com o seu volume. | nenhuma |
| `segredo` | Roda uma vez e termina: cria o segredo dos tokens e as senhas dos bancos e da fila, se o `.env` não definir. | nenhuma |

### Como um chamado é aberto

```mermaid
sequenceDiagram
    participant T as Tela
    participant G as Gateway
    participant C as Chamados
    participant I as Inventário
    participant F as Fila
    participant N as Notificações
    T->>G: POST /chamados (token)
    G->>C: POST /chamados (repassa o token)
    C->>C: confere o token
    C->>I: GET /ativos/1 (repassa o token, timeout 3 s)
    I->>I: confere o token
    alt Inventário no ar
        I-->>C: 200 equipamento
        C->>C: grava no banco-chamados
        C-)F: publica o evento ChamadoAberto
        C-->>T: 201 chamado aberto
        Note over F,N: depois, sem a tela esperar
        N->>F: lê o evento
        N->>N: grava o aviso no banco-notificacoes e confirma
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
docker compose stop notificacoes         # derruba as Notificações: os chamados abrem e os eventos esperam na fila
docker volume ls                         # um volume (banco) por serviço
docker compose exec banco-chamados psql -U helpdesk -d chamados -c "\dt"   # as tabelas de um banco
docker compose down                      # para tudo (os dados ficam nos volumes)
docker compose down --volumes            # para tudo e apaga os bancos
```

**Sem Docker** (Python 3.12 ou mais novo, um terminal para cada serviço, no PowerShell):

```powershell
pip install -r usuarios/requirements.txt -r chamados/requirements.txt -r notificacoes/requirements.txt -r gateway/requirements.txt
$env:JWT_SEGREDO = "o-mesmo-segredo-em-todos-os-terminais-123456"   # em todos os terminais
$env:PYTHONPATH = ".;.."                                             # em todos os terminais
cd usuarios;   uvicorn app.main:app --port 8001
cd inventario; uvicorn app.main:app --port 8002
cd chamados;   uvicorn app.main:app --port 8003
cd notificacoes; uvicorn app.main:app --port 8004
cd gateway;    uvicorn app.main:app --port 8000
```

Sem Docker não há fila (Redis): os chamados funcionam, mas os avisos não são gerados.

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

Cada serviço tem os próprios testes (99 no total), incluindo os **testes de segurança** adaptados a cada um.
Os testes do serviço de Chamados simulam os outros serviços e a fila, inclusive fora do ar e lentos.
Os do serviço de Notificações simulam a fila: evento repetido, evento inválido, fila e banco fora do ar.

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
docker compose start inventario
docker compose stop notificacoes
python testes_integracao/teste_ponta_a_ponta.py --notificacoes-fora    # chamados continuam abrindo
docker compose start notificacoes
python testes_integracao/teste_ponta_a_ponta.py --notificacoes-voltou  # o aviso chega depois
```

No **GitHub Actions**, a cada envio: os testes de cada serviço rodam separados, o `pip-audit` confere as
dependências, e um job sobe tudo com `docker compose`, faz o fluxo completo, derruba o Inventário e confere o 503, e derruba as Notificações para conferir que o aviso
chega depois que o serviço volta.

## Decisões que tomei

| Decisão | Por quê | O que custa |
|---|---|---|
| **Um PostgreSQL por serviço**, cada um no seu contêiner e volume | Nenhum serviço enxerga o banco do outro, e cada banco pode ser trocado ou escalado sozinho. A senha é gerada ao subir, fora do código. Nos testes, cada serviço usa SQLite em memória. | Quatro bancos para manter e fazer backup. |
| **Tela em contêiner próprio (Nginx)**, atrás do gateway | Front-end e back-end separados: a tela pode ser publicada sem mexer nos serviços. Continua no mesmo endereço (porta 8000). | Mais um contêiner. |
| **Sem chaves estrangeiras entre serviços.** `chamados` guarda só o id do usuário e do equipamento | Cada banco é de um serviço só. | Quem garante que o id existe é o serviço, por HTTP, na hora de abrir ou atribuir. |
| **O token leva o id e o perfil.** Cada serviço confere a assinatura e usa esses dados | Não precisa perguntar ao serviço de Usuários a cada requisição (menos rede, menos dependência). | Um usuário desativado continua entrando até o token vencer (60 min). `/auth/eu` confere no banco. |
| **Todo serviço confere o token**, mesmo atrás do gateway | Não confiar só na rede: se alguém chegar a um serviço por dentro, ainda precisa de token válido. | O segredo precisa ser o mesmo em todos os serviços. |
| **Contêiner `segredo`** cria um segredo aleatório num volume, lido pelos serviços | `docker compose up --build` funciona sem criar `.env` e sem segredo no código. | Em produção, defina `JWT_SEGREDO` no `.env`. |
| **Biblioteca `comum/`** (token, permissões, erros e cabeçalhos), copiada para dentro de cada imagem | A segurança é igual em todos os serviços, sem repetir código. | Uma mudança em `comum/` exige publicar de novo os serviços. |
| **Timeout de 3 s** nas chamadas entre serviços, com erro **503** | Se um serviço cair, o outro responde rápido com uma mensagem clara em vez de travar. | O gateway espera 5 s, mais que os serviços, para a mensagem do Chamados chegar até a tela. |
| **Disjuntor (circuit breaker) no gateway** | Depois que um serviço falha, o gateway responde 503 na hora por 5 s, sem esperar, e depois tenta de novo. Também impede que tentativas presas atrasem os outros serviços. | Por até alguns segundos depois de voltar, o serviço ainda aparece como fora do ar. |
| **Tempo de conexão de 1 s** no gateway (a resposta pode levar até 5 s) e loop `asyncio` | Conectar na rede interna leva milissegundos; com o serviço parado, o gateway desiste em 1 s. No `uvloop`, as procuras de nome ficavam em fila, e um serviço parado atrasava os pedidos para os outros (medido nos testes). | — |
| **Fuso de Brasília (`TZ`) nos contêineres** | Sem isso, o Docker usa UTC e o prazo do SLA aparecia 3 horas adiantado. | Para outro fuso, troque no `.env`. |
| **Tela com abas** (Todos, Atrasados, Em andamento, Concluídos, Gráficos, Inventário, Usuários e Meu perfil), **tema claro/escuro e situação dos serviços ao vivo** | Cada pessoa vê o resumo dos próprios chamados e troca a senha no perfil; técnicos cadastram equipamentos (com filtro por setor); o administrador cadastra usuários; clicar num chamado abre o detalhe com os comentários. O topo mostra, a cada 5 s, quais serviços estão no ar (pelo `/saude`); o tema escolhido fica salvo no navegador. | — |
| **Gateway em FastAPI + httpx**, que não conhece o segredo | Pequeno, fácil de ler e já serve a tela. Mesmo que seja invadido, não consegue criar tokens. | Mais um contêiner para manter. |
| **Rede interna (`internal: true`)** | Os serviços não têm porta publicada nem acesso à internet; só o gateway fica nas duas redes. | Para depurar um serviço, é preciso entrar pelo gateway ou pelo `docker compose exec`. |
| **O gateway sempre troca o `X-Forwarded-For`** | O limite de tentativas de login continua contando pelo endereço real de quem acessa, que o cliente não consegue falsificar. | — |
| **Notificações em um serviço próprio, por eventos numa fila (Redis Streams)** | Chamados só publica o que aconteceu (`ChamadoAberto`, `ChamadoAtribuido`, `ChamadoResolvido`) e não espera ninguém. Notificações lê no tempo dele, grava o aviso e só então confirma (`XACK`). Se Notificações cair, os chamados continuam abrindo e os eventos esperam na fila. | O aviso chega um pouco depois (consistência eventual). Se a própria fila cair, o chamado abre do mesmo jeito, mas o evento se perde (fica no log); a solução completa seria guardar o evento no banco de Chamados antes de publicar (padrão *outbox*). |
| **O mesmo evento não vira dois avisos** | O id do evento é único no banco de Notificações. Se o serviço cair entre gravar e confirmar, o evento é entregue de novo e ignorado. | — |
| **Redis em vez de RabbitMQ** | Uma imagem pequena, sem painel nem configuração extra; o Redis Streams já tem grupo de leitura e confirmação. | Para filas mais complexas (roteamento, várias filas), o RabbitMQ seria melhor. |
| **Dados de exemplo com ids combinados** (Ana é 2, Carla é 4, computador é 1...) | Cada serviço cria os seus dados ao subir, sem depender dos outros estarem no ar. | Os ids precisam ser os mesmos nos três `dados_exemplo.py`. |

## Resumo das modificações

**O que o desafio pede**

| # | Requisito | Feito? | Como ficou |
|---|---|---|---|
| 1 | Três serviços separados | ✅ | `usuarios`, `inventario` e `chamados`, cada um com o seu projeto, Dockerfile e contêiner |
| 2 | Um banco por serviço | ✅ | Um PostgreSQL por serviço, sem chave estrangeira entre bancos |
| 3 | Comunicação pela rede | ✅ | Chamados confere técnico e equipamento com `GET /usuarios/{id}` e `GET /ativos/{id}` |
| 4 | Tratamento de falhas | ✅ | Tempo limite de 3 s, erro 503 com mensagem clara e disjuntor no gateway |
| 5 | API Gateway na porta 8000 | ✅ | Único ponto de entrada; a tela continua no mesmo endereço |
| 6 | Tudo sobe com um comando | ✅ | `docker compose up --build`, sem ajuste manual |
| 7 | Mesmas funcionalidades | ✅ | Abrir, atribuir, mudar status, comentar e painel, com as mesmas regras de SLA e de status |
| 8 | Segurança mantida | ✅ | Todo serviço confere o token e repassa ao chamar outro; só o gateway tem porta; segredos fora do código; testes de segurança em cada serviço |
| 9 | README com diagrama, como rodar e decisões | ✅ | Este arquivo |

**Bônus**

| Bônus | Feito? | Como ficou |
|---|---|---|
| Notificações por evento | ✅ | Chamados publica `ChamadoAberto`, `ChamadoAtribuido` e `ChamadoResolvido` numa fila (Redis); o serviço de Notificações lê e grava os avisos |
| Testes por serviço | ✅ | 99 testes, separados por serviço, no GitHub Actions, e um teste de ponta a ponta com o Docker Compose |
| Rota de saúde | ✅ | `GET /saude` em cada serviço; o gateway mostra quais estão no ar |

**O que acrescentei além do pedido**

| O que | Onde |
|---|---|
| Tela num contêiner próprio (Nginx), separada do back-end | `frontend/` |
| Tela de login nova | tela inicial |
| Abas Atrasados, Em andamento e Concluídos | tela principal |
| Gráficos por status, prioridade, técnico e prazo | aba Gráficos |
| Cadastro de equipamentos, com filtro por setor | aba Inventário |
| Cadastro de usuários (só administrador) | aba Usuários |
| Perfil com o resumo dos próprios chamados e troca de senha (`PATCH /auth/senha`) | aba Meu perfil |
| Detalhe do chamado com os comentários | clique no título do chamado |
| Tema claro e escuro | botão de sol e lua, no topo |
| Situação dos serviços ao vivo | indicador *Serviços*, no topo |
| Rede interna, contêineres sem root e com sistema de arquivos somente leitura | `docker-compose.yml` |
| Contêiner `segredo`, que cria as senhas e o segredo dos tokens ao subir | `docker-compose.yml` |
| Conferência das dependências (`pip-audit`) e atualizações automáticas (Dependabot) | `.github/` |

## O que mudou em relação ao monólito

**Ficou melhor**

- Cada serviço é publicado, reiniciado e escalado sozinho, e pode ter um time próprio.
- Uma falha fica isolada: com o Inventário fora, login, usuários, lista de chamados, painel e
  chamados sem equipamento continuam funcionando.
- Cada serviço só tem o código e as dependências de que precisa (o gateway nem tem banco nem PyJWT).
- A tela mostra ao vivo quais serviços estão no ar, e o gateway responde na hora quando um deles cai (disjuntor).
- Os avisos viraram **eventos numa fila**: abrir um chamado não espera nem depende do serviço de Notificações.

**Ficou mais difícil**

- Agora existe **a rede no meio**: uma chamada de função virou uma requisição HTTP que pode demorar ou falhar.
  Por isso há timeout e tratamento de erro.
- Não há mais transação nem chave estrangeira entre os bancos; a consistência é conferida pelo serviço.
- Mais peças para subir, monitorar e testar (doze contêineres em vez de um).
- Com a fila, o aviso chega um pouco depois e o mesmo evento pode chegar duas vezes: o serviço de Notificações
  precisa ignorar os repetidos.
- O segredo dos tokens precisa ser compartilhado entre os serviços.

## Rotas

Todas passam pelo gateway (porta 8000) e exigem login, exceto `/auth/login`, `/saude` e a tela.

| Método | Rota | Serviço | Quem pode |
|---|---|---|---|
| POST | `/auth/login` | Usuários | Todos |
| GET | `/auth/eu` | Usuários | Logado |
| PATCH | `/auth/senha` | Usuários | Logado (troca a própria senha) |
| POST / GET | `/usuarios` | Usuários | Admin / logado (sem e-mail) |
| GET | `/usuarios/{id}` | Usuários | Logado (usada pelo Chamados) |
| POST / GET | `/ativos` | Inventário | Técnico e admin / logado |
| GET | `/ativos/{id}` | Inventário | Logado (usada pelo Chamados) |
| POST / GET | `/chamados` | Chamados | Logado (solicitante vê só os seus) |
| GET | `/chamados/painel` | Chamados | Logado |
| PATCH | `/chamados/{id}/atribuir` | Chamados | Técnico e admin |
| PATCH | `/chamados/{id}/status` | Chamados | Técnico e admin (solicitante: fechar ou reabrir) |
| POST | `/chamados/{id}/comentarios` | Chamados | Envolvidos |
| GET | `/notificacoes` | Notificações | Logado (só as próprias) |
| GET | `/saude` | Gateway (e cada serviço) | Todos |

## Estrutura

```
comum/                  # biblioteca comum: token, permissões, erros, cabeçalhos de segurança e a fila
usuarios/               # serviço de Usuários: app/, tests/, Dockerfile, requirements.txt
inventario/             # serviço de Inventário
chamados/               # serviço de Chamados (app/clientes.py faz as chamadas HTTP; app/eventos.py publica na fila)
notificacoes/           # serviço de Notificações (app/consumidor.py lê a fila)
gateway/                # API Gateway
frontend/               # a tela (web/) e o Nginx que serve ela
testes_integracao/      # teste de ponta a ponta pelo gateway
docker-compose.yml      # sobe tudo: tela, gateway, 4 serviços, 4 bancos, fila, segredo, volumes e redes
```

## Segurança

Veja o que está protegido em [SECURITY.md](SECURITY.md).
