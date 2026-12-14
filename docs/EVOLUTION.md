# Plano de Evolução — library-api-advanced

> Documento vivo, revisado semanalmente. Última revisão: 2026-12-14.
> Regra central: nenhuma mudança entra sem estar ligada a um objetivo desta página e sem manter ou melhorar as métricas da seção 2.

## 1. Identidade do projeto

- **Propósito:** "Library Studio": API e interface web de referência para gestão de acervo bibliográfico (CRUD de livros, busca com filtros, estatísticas e preenchimento de metadados por ISBN via OpenLibrary), publicada como demo do portfólio.
- **Tipo:** API REST (FastAPI) com frontend server-rendered (Jinja2 + JavaScript vanilla), em uma Function Python na Vercel.
- **Stack:** Python 3.12 (`.python-version`), FastAPI 0.143.0 (Starlette 1.7.0), Pydantic 2.14.4, pydantic-settings 2.16.4, SQLAlchemy 2.0.59 async + aiosqlite 0.22.1, Alembic 1.20.1, uvicorn 0.56.0, Jinja2 3.1.6, httpx 0.27.0, python-dotenv 1.2.4; dev (`requirements-dev.txt`): pytest 9.2.0 + pytest-asyncio 1.5.0, pytest-cov 7.1.0, ruff 0.17.7 (`ruff.toml`), mypy 2.4.1 (`mypy.ini`, plugin do Pydantic). Frontend com Lucide 1.48.0 (SRI) e ReDoc 2.5.4.
- **Gerenciador de pacotes:** pip com `requirements.txt` (runtime, instalado pela Function) e `requirements-dev.txt` (runtime + testes e lint), sem lock de hashes.
- **Deploy:** Vercel, preset FastAPI (entrypoint `app/main.py`), `vercel.json` só exclui testes e arquivos de desenvolvimento do bundle; produção em https://library-api-advanced.vercel.app. CI do GitHub só sob demanda (`workflow_dispatch`) desde 2026-11-06, por decisão FinOps do dono. Sem `DATABASE_URL`, usa SQLite efêmero em `/tmp` com seed.
- **Estrutura:**
  - `app/api/v1/` — rotas (`endpoints/books.py`, `router.py`);
  - `app/core/` — config, banco, ISBN, exportação CSV (`csv_export.py`), ETag (`etag.py`), cache, rate limit, headers de segurança, logging;
  - `app/models/`, `app/schemas/`, `app/repositories/`, `app/services/` — camadas de dados, DTOs, repositório e regras (inclui `demo_seed.py`);
  - `app/web/` — `templates/index.html`, `static/app.js`, `static/styles.css`;
  - `tests/` — pytest (`test_books.py`, `test_export.py`, `test_security.py`, `test_demo_mode.py`, `test_etag.py`, `conftest.py` com SQLite temporário e OpenLibrary simulada);
  - `alembic/` — migrações (`versions/0001_create_books_table.py`, testada em `tests/test_migrations.py`).
- **Comandos:** install `python -m venv .venv && pip install -r requirements.txt` · dev `uvicorn app.main:app --reload` · lint `ruff check . && ruff format --check .` · typecheck `mypy app` · test `pytest` (instalar `requirements-dev.txt`) · build não se aplica (`python -c "import app.main"` como verificação de import).

## 2. Estado atual (baseline)

| Verificação | Comando | Resultado | Data |
| --- | --- | --- | --- |
| Instalação | `python3.12 -m venv .venv && pip install -r requirements-dev.txt` | PASS (Python 3.12.3); `pip check` limpo | 2026-12-14 |
| Lint | `ruff check .` · `ruff format --check .` | 0 achados · 32 arquivos formatados | 2026-12-14 |
| Typecheck | `mypy app` (`mypy.ini`) | 0 erros em 19 arquivos | 2026-12-14 |
| Testes | `pytest -q -p no:cacheprovider` (também com `-W error::DeprecationWarning`) | 98 passando / 0 falhando (+2 de migração incluídos); com `-W error::DeprecationWarning` a coleta segue falhando pelo `opentelemetry-api` ≥ 1.46 (dependência transitiva do FastAPI 0.143, fora do código do projeto; ver B22) | 2026-12-14 |
| Cobertura | `pytest --cov=app --cov-fail-under=90` (gate no CI) | 98,15% total (650 statements, 12 sem cobertura) | 2026-12-14 |
| Latência local | `uvicorn` + cliente `httpx` sequencial, 500 requisições após 20 de aquecimento, SQLite com seed de 14 livros (x86_64, 2 vCPU) | `GET /api/v1/books/` p50 3,35 ms · p95 4,56 ms; `?search=a` p95 4,17 ms; `/lookup` não medido (depende da OpenLibrary real); não remedido neste ciclo | 2026-11-16 |
| Build | `python -c "import app.main"` + `uvicorn` local | import OK; `/health` 200 e `GET /api/v1/books/export.csv` 200 (`text/csv`, headers de segurança presentes); `GET /api/v1/books/{id}` com `ETag` e `304` coberto por teste; smoke local `/health` 200, `GET /api/v1/books/?sort=year` 200 e `GET /api/v1/books/` com `If-None-Match` → `304` | 2026-12-14 |
| Vulnerabilidades (audit) | `pip-audit -r requirements.txt` · `pip-audit -r requirements-dev.txt` (2.10.1) | runtime: 0 · dev: 0 | 2026-12-14 |
| CI no GitHub | API do GitHub (Actions) | workflow `CI` só sob demanda, nenhum run manual no ciclo; último commit da `main` antes do ciclo (`10cf54c`) com Vercel `success` e checks do Dependabot `success`; PRs #10 e #11 do Dependabot seguem abertos | 2026-12-14 |

Observações:
- 2026-12-14: patches uvicorn 0.56.0 (opção nova `--limit-connection-max-age`, desligada por padrão; `Connection: close` no shutdown) e ruff 0.17.7 (B23). F3 concluída na parte de cache HTTP: `ETag`/`304` também em `GET /api/v1/books/` (B24); o validador inclui o `X-Total-Count`, porque um livro criado fora da página altera o total sem alterar o corpo. Produção segue não verificável daqui (proxy recusa `*.vercel.app`). Pendentes no `pip list --outdated` só itens da seção 9 (FastAPI 0.168, Starlette 1.10, SQLAlchemy 2.1, httpx 0.29, aiofiles 25).
- 2026-12-07: patches SQLAlchemy 2.0.59 e pydantic-settings 2.16.4 (B20). Achado: a ordenação de `GET /api/v1/books/` não tinha desempate, então páginas por `skip` podiam repetir ou pular livros com o mesmo valor de ordenação (ex.: mesmo ano); corrigido com desempate por `id` na mesma direção (B21, teste de regressão vermelho antes da correção). O `opentelemetry-api` 1.46.x (puxado pelo FastAPI) depreciou `opentelemetry._logs`; o FastAPI 0.143 ainda importa o módulo antigo e o 0.165.2 já usa `opentelemetry.logs` quando disponível (B22, depende da decisão da seção 9). Starlette CVE-2026-54282 (baixa) e CVE-2026-54283 (alta) afetam só versões anteriores a 1.3.0/1.3.1; a 1.7.0 não é afetada.
- 2026-11-30: uvicorn 0.55.0 (B18). F3 implementada em parte: `ETag` forte (SHA-256 do JSON) e `304` com `If-None-Match` em `GET /api/v1/books/{id}`, com `Cache-Control: no-cache`; a paginação por cursor fica como F6. Starlette CVE-2026-48710 segue sem achado do `pip-audit` para 1.7.0. Smoke local: `/health` 200; o banco local criado pelo `uvicorn` foi removido.
- 2026-11-23: patches pydantic 2.14.4 e ruff 0.17.6 aplicados (B17). F2 (exportação CSV) implementada com neutralização de fórmulas (OWASP CSV Injection) e 11 testes novos. O PR #11 do Dependabot (grupo `python`, 4 updates) substitui o #9; o #10 (`aiofiles` 25) segue aberto; decisão continua com o dono (seção 9).
- 2026-11-16: B15 aplicado em três grupos (dev, banco/servidor, Pydantic); SQLAlchemy ficou na linha 2.0 (2.0.57). O pytest-asyncio 1.5.0 avisa quando `asyncio_default_fixture_loop_scope` não está definido; fixado em `function` (comportamento atual). O PR #9 do Dependabot agrupa 12 updates, incluindo SQLAlchemy 2.1 e `httpx` 0.28, que estão na seção 9; o PR #10 sobe `aiofiles` para 25 (mesma decisão).
- 2026-11-09: produção segue não verificada (o proxy do ambiente bloqueia `*.vercel.app`; `curl` sem resposta). Pins de fevereiro ainda desatualizados (uvicorn 0.54.0, SQLAlchemy 2.0.27, alembic 1.13.1, pydantic-settings 2.2.1 etc.), sem advisories: virou o B15.
- 2026-11-02: FastAPI 0.143.0 + Starlette 1.7.0 entraram no PR #5 e pytest 9.0.3 no PR #7, ambos mergeados pelo dono; o audit zerou.
- O PR #1 da padronização (2026-10-10) resolveu XSS armazenado, `.venv310`/`library.db`/`__pycache__` versionados (`git ls-files` limpo: 0 ocorrências), rate limit, kill switch, CSP e limites de entrada. Não entram como pendentes.
- Produção não verificada neste ambiente (saída de rede restrita). Persistência durável (Postgres) não está configurada: a demo reinicia o acervo a cada cold start.
- O histórico ainda carrega cerca de 800 mil linhas de `.venv310` removidas em 2026-10-10 (`.git` com 18 MB); purga exige reescrita de histórico e aprovação.

## 3. Histórico e trajetória

- **Fase 1 — base (2025-12-11):** refatoração para FastAPI + SQLAlchemy async em camadas, testes e CI; commit com `.venv310` inteiro versionado (cerca de 3.900 arquivos).
- **Fase 2 — redesign (2026-01-22 a 2026-02-03):** "senior upgrades", UI glassmorphism, revisão da arquitetura de backend e licença MIT.
- **Fase 3 — padronização (2026-10-10, PR #1):** `.gitignore`, remoção do venv/banco/bytecode do índice, correção de XSS, proteção das rotas de escrita, Python 3.12 no CI, modo demo na Vercel com SQLite efêmero e seed, três correções seguidas de resiliência do seed.
- **Fase 4 — identidade (2026-10-10/11, PRs #2 a #4):** footer e metadados de autoria, renomeação para "Library Studio", remoção de selos e textos "senior".
- **Churn (últimos 50 commits, sem o venv):** `README.md` (8), `app/web/templates/index.html` (7), `app/main.py` (7), `app/web/static/styles.css` (6), `app/core/config.py` (6). O seed de demo exigiu três `fix:` consecutivos, sinal de inicialização frágil.
- **Débitos herdados:** pins de fevereiro de 2026 nunca atualizados, CI só com pytest, README com afirmações de marketing ("performance extrema", "experiência excepcional") sem medição, Alembic sem nenhuma migração versionada.

## 4. Objetivos definidos (critério de parada)

| # | Eixo | Objetivo | Métrica | Baseline | Meta | Prioridade | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| O1 | Funcionamento | Produção saudável e CI que barra regressões | `/health` 200 em produção; jobs do CI (pytest, lint, typecheck, audit) | não verificado; CI só pytest | 200; 4 checks verdes por 4 semanas | P0 | ativo (com o CI sob demanda, a meta de 4 semanas precisa ser redefinida, ver seção 9) |
| O2 | Cobertura de testes | Cobrir repositório e serviço | cobertura de `app/` · menor módulo | 86% · 62% | ≥ 90% · ≥ 80% | P2 | monitorado (meta atingida em 2026-11-02: 98% · 94%) |
| O3 | Segurança | Zerar vulnerabilidades conhecidas | achados do `pip-audit` | 24 | 0 | P0 | monitorado (meta atingida; `pip-audit` no CI) |
| O4 | Performance | Medir latência das rotas principais | p95 de `GET /api/v1/books` e `/lookup` (cache quente) em teste local | não medido | baseline registrado; `GET /books` p95 ≤ 50 ms local | P3 | monitorado (2026-11-16: p95 4,56 ms local) |
| O5 | Qualidade/Manutenibilidade | Lint e tipos limpos com config versionada | achados ruff · erros mypy | 124 · 11 | 0 · 0 | P1 | monitorado (meta atingida em 2026-11-02; mypy no CI) |
| O6 | Dados | Persistência durável e schema migrado | migrações Alembic versionadas; dados sobrevivem a redeploy | 0 migrações; SQLite efêmero | 1+ migração inicial; livro criado persiste após redeploy (com aprovação de Postgres) | P2 | ativo (migração inicial feita em 2026-11-09; falta a persistência, B9) |

## 5. Guardrails

- Mudança só com objetivo associado (O#) ou item de backlog (B#); refatoração sem ganho mensurável é proibida.
- Nenhuma métrica da seção 2 pode piorar; se piorar, a mudança é revertida.
- Upgrade de versão major, mudança de arquitetura, remoção de funcionalidade e alteração de deploy exigem aprovação do dono (entram em "Decisões pendentes").
- No máximo uma feature nova por semana, de risco baixo, atrás de testes.
- Testes nunca tocam `library.db` local, banco real nem a OpenLibrary real (mock obrigatório).
- Conteúdo do usuário entra no DOM só por `textContent`; nenhum script inline na interface; script externo só com versão exata e SRI.
- Rotas de escrita mantêm kill switch, rate limit e limite de corpo; mudanças nesses limites exigem teste.
- Sem reescrita de histórico (purga do `.venv310`) sem aprovação explícita.

## 6. Backlog priorizado

- P0 = quebra funcionamento/segurança · P1 = risco alto · P2 = qualidade · P3 = melhoria

- [x] **B1 (P0, O3)** (Jinja2 e dotenv em `b04b570`; FastAPI 0.143.0 + Starlette 1.7.0 no PR #5 do dono) Atualizar FastAPI/Starlette para versões sem advisories (Starlette ≥ 1.3.1 implica FastAPI recente; major de fato, com aprovação), Jinja2 ≥ 3.1.6 e python-dotenv ≥ 1.2.2 — `pip-audit -r requirements.txt` com 0 no runtime; 58 testes passando.
- [x] **B2 (P0, O3/O1)** (2026-11-02, `955cd00`) Adicionar `pip-audit` ao CI — job falha em qualquer achado do runtime.
- [x] **B3 (P1, O5)** (2026-10-26, `843d84e`; pytest continua 8.0.0 no dev porque a 9 é major) Separar `requirements-dev.txt` (pytest ≥ 9.0.3, pytest-asyncio, pytest-cov, ruff, mypy) do runtime — bundle da Function sem pytest; `pip install -r requirements.txt` não instala pacotes de teste.
- [x] **B4 (P1, O5)** (2026-10-26, `d96eb36`; `ruff.toml` em vez de `pyproject.toml`, que o projeto não tem; `BookStatus` virou `StrEnum` e os genéricos usam PEP 695, sem mudança de valor gravado ou serializado) Versionar configuração de ruff (`pyproject.toml`) e aplicar `ruff check --fix` + `ruff format` — `ruff check .` e `ruff format --check .` com 0 no CI.
- [x] **B5 (P1, O5)** (2026-11-02, `8fc31a4`; `async_sessionmaker` no lugar de `sessionmaker(class_=AsyncSession)`, plugin do Pydantic para `Settings`) Corrigir os 11 erros de `mypy app` (tipos de retorno do repositório, `order_by` tipado) e rodar no CI — `mypy app` com 0.
- [ ] **B6 (P1, O1)** Smoke de produção registrado — `/health` 200, `/` com HTML, `/docs` carregando, headers CSP/`nosniff`/`Referrer-Policy` presentes; anotado na seção 10.
- [x] **B7 (P2, O2)** (2026-11-02, `16c4eeb`; repositório e serviço ≥ 99%) Testes de repositório e serviço (paginação, filtros de ano, falha da OpenLibrary, cache expirado) — `book_repository.py`, `book_service.py` e `base.py` ≥ 80%; total ≥ 90% com `--cov-fail-under=90` no CI.
- [x] **B8 (P2, O6)** (2026-11-09, `6d7bd7e`; `compare_metadata` vazio e downgrade testado; teste falha se a migração divergir dos modelos) Gerar a migração Alembic inicial a partir dos modelos e testar `alembic upgrade head` em SQLite temporário — teste de CI aplica a migração e compara com `Base.metadata`.
- [ ] **B9 (P2, O6)** Persistência durável com Postgres gerenciado (com aprovação de serviço externo) — livro criado por POST é lido após redeploy; `DATABASE_URL` só nas env vars da Vercel.
- [x] **B10 (P2, O5)** (2026-11-09, `5dd2ec6`; seção de autoria intacta) Reescrever o README sem afirmações não medidas e com comandos reais (lint, typecheck, cobertura) — cada afirmação aponta para código ou teste.
- [x] **B11 (P2, O3)** (2026-11-09, `9fc0cd2`; Dependabot mensal, alinhado à política de CI sob demanda; SHAs conferidos com `git ls-remote`) Fixar actions por SHA e adicionar Dependabot (`pip`, `github-actions`) — PRs semanais com CI completo.
- [x] **B13 (P1, O1)** (2026-11-02, run de `5d679ba` executou todos os passos) Restabelecer a execução do CI (job não chega a um runner desde 2026-10-24) — conferir cobrança/minutos do Actions da conta; próximo push com o job executando os passos.
- [x] **B14 (P2, O3)** (PR #7 do dono, `8fc50c9`) pytest 9.0.3 em `requirements-dev.txt` (major, com aprovação) — `pip-audit -r requirements-dev.txt` sem o PYSEC do pytest; 58 testes passando.
- [x] **B15 (P2, O1)** (2026-11-16, `eb42bd6` dev, `166f549` banco/servidor, `13ac009` Pydantic; SQLAlchemy 2.0.57, ainda na linha 2.0) Atualizar pins antigos dentro da major (`uvicorn` 0.27 → 0.54, `aiosqlite` 0.19 → 0.22, `alembic` 1.13 → 1.20, `pydantic-settings` 2.2 → 2.16, `greenlet`, `ruff` 0.17.4, `pytest` 9.2.0), um grupo por vez — suíte, mypy e teste de migração verdes; `pip-audit` 0. FastAPI/Starlette, `httpx` 0.28, SQLAlchemy 2.1 e `aiofiles` 25 ficam para decisão (seção 9).
- [ ] **B16 (P2, O5)** Decidir os PRs do Dependabot (2026-12-14: #10 e #11 seguem abertos; 2026-12-07: #10 e #11 seguem abertos; 2026-11-23: #8 e #9 já fechados; abertos #10 `aiofiles` 25 e #11, grupo `python` com 4 updates que inclui as subidas da seção 9) — PRs fechados ou mergeados com motivo; suíte verde.
- [x] **B17 (P3, O1)** (2026-11-23, `e371607`) Manter patches da mesma minor atualizados (pydantic 2.14.3 → 2.14.4, ruff 0.17.5 → 0.17.6) — suíte, mypy e `pip-audit` verdes.
- [x] **B18 (P3, O1)** (2026-11-30, `41bc52f`) uvicorn 0.54.0 → 0.55.0 — suíte com `-W error::DeprecationWarning`, `pip check` e `pip-audit` verdes.
- [x] **B19 (P3, O4)** (2026-11-30, `fd88c90`; F3 parcial) `ETag` e GET condicional em `GET /api/v1/books/{id}` — 200 com `ETag` e `Cache-Control: no-cache`; `304` sem corpo quando `If-None-Match` casa (comparação fraca, `*` e lista); tag muda após `PUT`; 404 sem `ETag`; 13 testes novos.
- [x] **B20 (P3, O1)** (2026-12-07, `aaa2753`) Patches na mesma linha: SQLAlchemy 2.0.57 → 2.0.59, pydantic-settings 2.16.3 → 2.16.4 — suíte, mypy, `pip check` e `pip-audit` verdes.
- [x] **B21 (P2, O1)** (2026-12-07, `4f6c03f`) Desempate por `id` na ordenação da listagem e da exportação — páginas com `skip`/`limit` não repetem nem pulam livros com valores empatados; teste parametrizado (`asc`/`desc`) falhava antes da correção.
- [x] **B23 (P3, O1)** (2026-12-14, `930bff0`) Patches uvicorn 0.55.0 → 0.56.0 e ruff 0.17.6 → 0.17.7 — suíte, mypy, `pip check`, `pip-audit` e smoke local verdes.
- [x] **B24 (P3, O4)** (2026-12-14, `c416838`; F3) `ETag` e GET condicional em `GET /api/v1/books/` — `304` sem corpo com `If-None-Match`; tag muda quando o total muda fora da página e entre ordenações; 3 testes novos.
- [ ] **B22 (P2, O1)** Eliminar o `DeprecationWarning` de `opentelemetry._logs` importado pelo FastAPI 0.143 (aparece com `opentelemetry-api` ≥ 1.46) — `pytest -W error::DeprecationWarning` verde. Caminho sem pin artificial: FastAPI ≥ 0.165.2 (decisão da seção 9).
- [x] **B12 (P3, O4)** (2026-11-16, sem commit de código; números na seção 2 e na seção 10; `/lookup` não medido para não chamar a OpenLibrary real) Medir latência local com `httpx.AsyncClient` em loop e registrar p95 — números na seção 10, sem afirmar desempenho no README sem essa medição.

## 7. Radar técnico

| Data | Item | Fonte | Veredito (adotar / avaliar / descartar) | Motivo |
| --- | --- | --- | --- | --- |
| 2026-12-14 | uvicorn 0.56.0 | https://newreleases.io/project/pypi/uvicorn/release/0.56.0 | adotado (`930bff0`) | Minor 0.x sem quebra para o uso do projeto (opção nova desligada por padrão); suíte e smoke verdes (B23). |
| 2026-12-14 | ruff 0.17.7 | https://pypi.org/project/ruff/ | adotado (`930bff0`) | Patch; 0 achados e formato inalterado. |
| 2026-12-14 | FastAPI 0.168.0 / Starlette 1.10.0 / httpx 0.29.0 | https://fastapi.tiangolo.com/release-notes/ | monitorar (seção 9) | Sem advisories nas versões atuais (`pip-audit` 0); subidas seguem decisão do dono. |
| 2026-12-14 | Starlette CVE-2026-48817 / CVE-2026-48818 (citados no rastreador do Debian) | https://security-tracker.debian.org/tracker/CVE-2026-48818 | monitorar | `pip-audit` sem achado para Starlette 1.7.0; detalhes de faixa afetada não confirmados nesta revisão. |
| 2026-12-07 | opentelemetry-api 1.46.0 (`opentelemetry._logs` depreciado em favor de `opentelemetry.logs`) | https://newreleases.io/project/pypi/opentelemetry-api/release/1.46.0 | avaliar (B22) | Dependência transitiva do FastAPI; o FastAPI 0.143 dispara o aviso e o 0.165.2 já trata o módulo novo. |
| 2026-12-07 | FastAPI 0.165.2 | https://fastapi.tiangolo.com/release-notes/ | avaliar (seção 9) | Resolveria B22; subida continua decisão do dono. |
| 2026-12-07 | Starlette CVE-2026-54282 / CVE-2026-54283 | https://advisories.gitlab.com/pypi/starlette/CVE-2026-54283/ | descartar (não afeta) | Corrigidas em 1.3.0 e 1.3.1; projeto em 1.7.0; `pip-audit` 0. |
| 2026-12-07 | SQLAlchemy 2.0.59 / pydantic-settings 2.16.4 | https://pypi.org/project/SQLAlchemy/ | adotado (`aaa2753`) | Patches na mesma linha (B20). |
| 2026-11-30 | RFC 9110 (ETag, If-None-Match com comparação fraca, 304) | https://www.rfc-editor.org/rfc/rfc9110#name-if-none-match | adotado (`fd88c90`) | Base da F3 parcial (O4). |
| 2026-11-30 | uvicorn 0.55.0 | https://pypi.org/project/uvicorn/ | adotado (`41bc52f`) | Minor 0.x sem quebra para o uso do projeto; suíte verde. |
| 2026-11-30 | FastAPI 0.164/0.165 (limites configuráveis de corpo e formulário) | https://fastapi.tiangolo.com/release-notes/ | monitorar | Poderia substituir o limite de corpo próprio; subida segue na seção 9. |
| 2026-11-30 | Starlette CVE-2026-48710 | https://nvd.nist.gov/vuln/detail/CVE-2026-48710 | monitorar | `pip-audit` segue sem achado para 1.7.0. |
| 2026-11-23 | pydantic 2.14.4 / ruff 0.17.6 (patches) | https://pydantic.dev/docs/validation/latest/get-started/changelog/ | adotado (`e371607`) | Patch sem mudança de API; suíte e mypy verdes (B17). |
| 2026-11-23 | OWASP CSV Injection (prefixar `'` em células iniciadas por `=`, `+`, `-`, `@`, tab, CR) | https://owasp.org/www-community/attacks/CSV_Injection | adotado (`8b0d11f`) | Requisito de segurança da F2: o acervo é editável publicamente. |
| 2026-11-23 | Starlette CVE-2026-48710 (validação do header Host) | https://nvd.nist.gov/vuln/detail/cve-2026-48710 | monitorar | `pip-audit` sem achados para Starlette 1.7.0; reavaliar se o banco de advisories mudar. |
| 2026-11-23 | FastAPI 0.165.0 / Starlette 1.10.0 / SQLAlchemy 2.1.9 / httpx 0.28.1 | https://fastapi.tiangolo.com/release-notes/ | monitorar | Sem advisories nas versões atuais; subidas seguem na seção 9 (PR #11 do Dependabot). |
| 2026-11-16 | uvicorn 0.54.0, aiosqlite 0.22.1, alembic 1.20.1, SQLAlchemy 2.0.57 | https://pypi.org/project/uvicorn/ | adotado (`166f549`) | Pins de fevereiro atualizados na mesma major/linha (B15); teste de migração verde. |
| 2026-11-16 | pytest-asyncio 1.5.0 (`asyncio_default_fixture_loop_scope`) | https://pytest-asyncio.readthedocs.io/en/stable/reference/configuration.html | adotado (`eb42bd6`) | Escopo explícito evita mudança silenciosa de comportamento em versões futuras. |
| 2026-11-16 | FastAPI 0.163.1 / Starlette 1.10.0 | https://fastapi.tiangolo.com/release-notes/ | monitorar | Sem advisories nas versões atuais; nenhum objetivo ativo pede a subida. |
| 2026-11-09 | Alembic `compare_metadata` para teste de paridade schema × modelos | https://alembic.sqlalchemy.org/en/latest/api/autogenerate.html | adotado (`6d7bd7e`) | Garante que a migração inicial (O6) não diverge dos modelos. |
| 2026-11-09 | SQLAlchemy 2.1 (série nova, com guia de migração) | https://docs.sqlalchemy.org/en/21/changelog/migration_21.html | avaliar | Mudanças de comportamento documentadas; projeto em 2.0.27; decisão na seção 9. |
| 2026-11-09 | `actions/checkout` v7.0.1 e `actions/setup-python` v7.1.0 por SHA | https://github.com/actions/setup-python/releases | adotado (`9fc0cd2`) | Referência imutável no workflow (B11). |
| 2026-11-02 | `concurrency = greenlet` no coverage.py | https://coverage.readthedocs.io/en/latest/config.html | adotado (`16c4eeb`) | SQLAlchemy async roda em greenlets; sem isso a cobertura aparece subestimada. |
| 2026-11-02 | Starlette 1.10.0 e FastAPI 0.162.0 disponíveis | https://fastapi.tiangolo.com/release-notes/ | monitorar | `pip-audit` sem achados nas versões atuais; sem objetivo ativo que peça a subida. |
| 2026-10-26 | FastAPI 0.162.0 aceita `starlette>=0.46.0` | https://fastapi.tiangolo.com/release-notes/ | adotar (com aprovação, B1) | Permite Starlette 1.3.1, que fecha os 14 achados restantes. |
| 2026-10-26 | Starlette 1.0 (marco de API estável, março de 2026) | https://simonwillison.net/2026/mar/22/starlette | avaliar com B1 | Saída da linha 0.x; revisar middlewares e `TemplateResponse` nos testes. |
| 2026-10-26 | Jinja2 3.1.6 e python-dotenv 1.2.4 | https://pypi.org/project/Jinja2/ | adotado (`b04b570`) | Patch/minor sem mudança de API; 58 testes verdes. |
| 2026-10-23 | Starlette 1.x (correções de DoS e path handling) | https://www.starlette.io/release-notes/ | adotar (com aprovação) | 8 IDs abertos na 0.36.3; exige subir FastAPI junto. |
| 2026-10-23 | FastAPI recente com Pydantic 2.1x | https://fastapi.tiangolo.com/release-notes/ | adotar | Necessário para Starlette corrigido; validar `Depends` e respostas de erro nos testes. |
| 2026-10-23 | pytest 9 (correção PYSEC-2026-1845) | https://docs.pytest.org/en/stable/changelog.html | adotar | Dev-only, mas aparece no audit por estar no mesmo `requirements.txt`. |
| 2026-10-23 | Ruff como lint + format | https://docs.astral.sh/ruff/ | adotar | Mesmo padrão dos outros repositórios Python do portfólio. |
| 2026-10-23 | FastAPI na Vercel (preset e limites de Function) | https://vercel.com/docs/frameworks/backend/fastapi | avaliar | Confirmar tamanho de bundle e cold start após o upgrade de dependências. |
| 2026-10-23 | `uv lock` com hashes | https://docs.astral.sh/uv/concepts/projects/sync/ | avaliar | Lock reprodutível; muda o fluxo de instalação, requer aprovação. |

## 8. Ideias de features

| # | Feature | Valor para o usuário/portfólio | Risco | Status (proposta / aprovada / implementada / descartada) |
| --- | --- | --- | --- | --- |
| F1 | Empréstimos (entidade `Loan`, prazo, devolução, atraso) | Regra de negócio real além de CRUD; demonstra transações e estados | médio (schema novo + migração) | proposta |
| F2 | Exportar acervo em CSV | Reuso em planilha; demonstra streaming de resposta | baixo | implementada (2026-11-23, `8b0d11f`; resposta em memória limitada a `DEMO_MAX_BOOKS`, sem streaming) |
| F3 | Paginação por cursor e ETag em `GET /books` | Demonstra boas práticas de API e cache HTTP | baixo | implementada (2026-11-30, `fd88c90`: ETag no detalhe; 2026-12-14, `c416838`: ETag na listagem; cursor virou F6) |
| F6 | Paginação por cursor em `GET /books` | Paginação estável com inserções concorrentes | médio (reavaliado em 2026-12-07: chave de cursor precisa tratar `year` nulo e os quatro campos de ordenação; o desempate por `id` do B21 é pré-requisito e já está feito) | proposta |
| F4 | Busca textual (FTS5 no SQLite / `tsvector` no Postgres) | Busca por relevância; demonstra índices | médio (depende do banco escolhido) | proposta |
| F5 | Auditoria de alterações (quem/quando, sem PII) | Rastreabilidade; demonstra modelagem de eventos | médio | proposta |

## 9. Decisões pendentes do dono

- Persistência: Postgres gerenciado (Neon via Vercel Marketplace) ou manter SQLite efêmero com seed?
- Purgar `.venv310` do histórico (reescrita + force-push) ou manter o histórico como está?
- Escrita pública: manter CRUD aberto com rate limit ou passar a demo para somente leitura com escrita protegida?
- Com o CI só sob demanda, redefinir a meta de O1 ("4 checks verdes por 4 semanas"), por exemplo um run manual verde antes de cada divulgação?
- Subir SQLAlchemy para 2.1, `httpx` para 0.28 e `aiofiles` para 25 (mudanças de comportamento documentadas; PRs #10 e #11 do Dependabot) ou manter a linha atual?
- Subir FastAPI 0.143 → 0.165.2 e Starlette 1.7 → 1.10 (sem advisories nas atuais; o FastAPI novo também elimina o aviso de depreciação do B22) ou manter?
- Locale: PT-BR apenas ou PT-BR + EN (inclusive mensagens de erro da API)?

## 10. Registro semanal

| Data | Auditoria | Mudanças (commits) | Métricas | Próximo foco |
| --- | --- | --- | --- | --- |
| 2026-10-23 | Documento inicial e baseline | — | ver seção 2 | B1, B2 (O3) |
| 2026-10-26 | CI sem executar (job não chega ao runner); 24 achados de audit | `b04b570` fix (Jinja2, dotenv), `843d84e` build (requirements-dev), `d96eb36` style (ruff + CI); docs | audit runtime 24 → 14; ruff 124 → 0; formato 17 → 0 arquivos pendentes; testes 58 → 58; cobertura 86% → 86%; mypy 11 → 11 | B13 (CI), aprovação de B1, B5, B2 depois de B1. Nenhuma feature neste ciclo |
| 2026-11-02 | Audit zerado pelos PRs #5 e #7 do dono; cobertura estava subestimada (greenlet); último CI sem executar passos | `8fc31a4` fix (mypy + CI), `16c4eeb` test (camada de dados + gate), `955cd00` ci (pip-audit); docs | testes 58 → 67; cobertura 86% → 98%; mypy 11 → 0; audit runtime 14 → 0; O2, O3 e O5 monitorados | B6 (produção), B8, B11. Nenhuma feature neste ciclo |
| 2026-11-09 | CI virou sob demanda (`0e3d4b6`), sem run nos pushes; produção segue não verificável daqui; pins de fevereiro sem advisories | `6d7bd7e` feat (migração inicial + teste, B8), `9fc0cd2` ci (SHA + Dependabot, B11), `5dd2ec6` docs (README, B10); docs | testes 67 → 69; cobertura 98% → 97,97% (mesmos 12 statements sem cobertura; arredondamento); ruff/mypy 0; audit 0 | B15, B6 (produção). Nenhuma feature neste ciclo |
| 2026-11-16 | Suíte verde; CI sob demanda, sem run; 3 PRs do Dependabot abertos (#8–#10); produção segue não verificável daqui | `eb42bd6`, `166f549`, `13ac009` chore (deps, B15); B12 medido sem código; docs | testes 69 mantidos; cobertura 97,97% mantida; ruff/mypy 0; audit 0; pins desatualizados na major 9 → 0 (restam FastAPI/Starlette e majors da seção 9); latência não medida → p95 4,56 ms | B16 (PRs do Dependabot), B6 (produção). Nenhuma feature neste ciclo (F2/F3 seguem propostas) |
| 2026-11-23 | Suíte verde; CI sob demanda, sem run; PRs #10 e #11 do Dependabot abertos; produção segue não verificável daqui (proxy bloqueia `*.vercel.app`) | `e371607` chore (deps, B17), `8b0d11f` feat (F2, exportação CSV); docs | testes 69 → 80; cobertura 97,97% → 98,07%; ruff/mypy 0; audit 0 | B16 (PRs do Dependabot, decisão do dono), B6 (produção). F3 segue proposta |
| 2026-11-30 | Suíte verde; CI sob demanda, sem run; PRs #10 e #11 do Dependabot abertos; produção segue não verificável daqui | `41bc52f` chore (uvicorn, B18), `fd88c90` feat (ETag, B19/F3 parcial); docs | testes 80 → 93; cobertura 98,07% → 98,13%; ruff/mypy 0; audit 0 | B16 (PRs do Dependabot, decisão do dono), B6 (produção). F6 proposta |
| 2026-12-07 | Suíte verde; CI sob demanda, sem run; Vercel `success`; PRs #10 e #11 do Dependabot abertos; ordenação sem desempate encontrada; aviso de depreciação novo vindo do `opentelemetry-api` 1.46; produção segue não verificável daqui | `aaa2753` chore (deps, B20), `4f6c03f` fix (desempate, B21); docs | testes 93 → 95; cobertura 98,13% → 98,14%; ruff/mypy 0; audit 0 | B22 e B16 (decisão do dono sobre FastAPI e PRs), B6 (produção). Nenhuma feature neste ciclo (nenhuma aprovada; F6 reavaliada para risco médio) |
| 2026-12-14 | Suíte verde; CI sob demanda, sem run; Vercel `success` no último commit; PRs #10 e #11 do Dependabot abertos; produção segue não verificável daqui | `930bff0` chore (deps, B23), `c416838` feat (ETag na listagem, B24/F3); docs | testes 95 → 98; cobertura 98,14% → 98,15%; ruff/mypy 0; audit 0 | B22 e B16 (decisão do dono sobre FastAPI e PRs), B6 (produção). F6 segue proposta (risco médio) |
