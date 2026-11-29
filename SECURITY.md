# Segurança

Este projeto é didático, mas segue práticas de segurança reais. A versão em
microsserviços mantém tudo o que o monólito protegia e acrescenta as proteções
que passam a ser necessárias quando há rede entre as partes.

## O que está protegido

| Risco | Proteção |
|---|---|
| Acesso sem login | **Todo serviço confere o token** antes de responder, mesmo atrás do gateway. Só `/auth/login`, `/saude` e a tela são abertos. |
| Acesso direto aos serviços | **Só o gateway publica porta** (8000, só em `127.0.0.1`). Usuários, Inventário, Chamados, Notificações, a fila e os bancos ficam numa rede interna do Docker, sem portas e sem acesso à internet. |
| Segredo dos tokens | Vem do `.env` (`JWT_SEGREDO`) ou é gerado ao subir pelo contêiner `segredo` e lido pelos serviços em modo somente leitura. Nunca está no código. O gateway não recebe o segredo. |
| Fila de eventos | O Redis só aceita conexões com senha, gerada pelo contêiner `segredo` (fora do código), e roda sem root e com o sistema de arquivos somente leitura. Um evento fora do formato é descartado sem travar a fila, e um evento repetido não vira dois avisos. |
| Chamadas entre serviços | O serviço de Chamados **repassa o token do usuário** (`Authorization`) ao chamar Usuários e Inventário, que conferem o token de novo. |
| Serviço fora do ar | Toda chamada entre serviços tem **timeout** e vira um erro **503** claro, sem travar e sem expor detalhes internos. |
| Cabeçalhos forjados | O gateway só repassa `Authorization`, `Content-Type` e `Accept`, e **sempre troca** o `X-Forwarded-For` pelo endereço real de quem acessa. |
| Senhas vazadas do banco | Senhas guardadas só como hash **scrypt** com sal aleatório, no banco do serviço de Usuários. A senha nunca é salva nem devolvida pela API. |
| Adivinhar senhas | Bloqueio temporário após 5 tentativas erradas (por e-mail e endereço real). Mensagem igual para e-mail inexistente e senha errada. |
| Token falsificado | Token assinado (HS256) com validade, emissor, algoritmo e perfil conferidos (tokens `alg: none` ou com perfil inventado são recusados). |
| Ver ou mexer no que não é seu | Permissões por perfil: o solicitante só vê os próprios chamados e notificações; só técnicos e administradores atribuem e resolvem; só administradores criam usuários. |
| Agir em nome de outra pessoa | O solicitante e o autor do comentário vêm do token, não do corpo da requisição. Campos extras são recusados. |
| Descobrir o que existe | Chamado de outra pessoa responde "não encontrado" (404). A lista de usuários não mostra e-mails. |
| XSS na tela | Todo texto vindo da API é escapado antes de entrar no HTML; política CSP só permite scripts do próprio servidor. |
| Clickjacking e outros | Cabeçalhos `X-Frame-Options`, `X-Content-Type-Options`, `Referrer-Policy`, `Permissions-Policy` em todos os serviços. |
| Dados enormes | Limites de tamanho em todos os campos e corpo da requisição limitado a 64 KB (no gateway e em cada serviço). |
| SQL injection | Acesso ao banco só pelo SQLAlchemy, com parâmetros. |
| Erros que vazam detalhes | Erros de banco respondem com mensagem genérica. |
| Dependências vulneráveis | Versões fixas por serviço, `pip-audit` de cada serviço no GitHub Actions e Dependabot semanal. |
| Contêineres | Rodam como usuário sem privilégios, sistema de arquivos somente leitura, sem capacidades extras. |

## Antes de usar em produção

- Defina `JWT_SEGREDO` com pelo menos 32 caracteres aleatórios (o mesmo para todos os serviços).
- Rode com `DADOS_EXEMPLO=0` (os usuários de exemplo têm senha conhecida) e `DOCS=0`.
- Coloque o gateway atrás de HTTPS (por exemplo, um proxy reverso com certificado).
- Troque o SQLite por um banco gerenciado por serviço (PostgreSQL) com backup.
- O limite de tentativas de login fica em memória: com várias cópias do serviço de Usuários, use um armazenamento compartilhado (Redis).
- Um usuário desativado continua com acesso até o token vencer: mantenha `TOKEN_MINUTOS` curto.

## Como relatar um problema

Encontrou uma falha? Não abra uma issue pública: envie os detalhes diretamente ao professor.
