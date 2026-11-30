# Arquitetura Definitiva — INFINITY AI (CodeMind)

> Regra fundamental: **nenhuma alteração é aplicada ao código sem aprovação explícita, individual, do usuário.**

## 1. Visão geral

Monólito modular (FastAPI) + SPA (React/TypeScript). Processamento da análise em background
(`BackgroundTasks` agora; Celery/Redis é o caminho de evolução, a interface `run_analysis` já isola isso).

```
┌──────────────┐  ZIP   ┌───────────────────────── Backend FastAPI ─────────────────────────┐
│  React (Vite)│ ─────► │ API v1 ─► Projects / Versions / Suggestions / Export               │
│  - Projetos  │ ◄───── │            │                                                       │
│  - Revisão   │  JSON  │            ▼                                                       │
│  - Aprovação │        │  Pipeline de versão (background)                                   │
└──────────────┘        │  1. Safe Extract  → storage/<proj>/<ver>/src                       │
                        │  2. Diff Engine   → added / modified / removed vs. versão anterior │
                        │  3. Static Analyzer (AST + regras) → achados determinísticos       │
                        │  4. AI Engine (LLM) → sugestões com trecho original + substituição │
                        │  5. Suggestions = PENDING (aguardam o usuário)                     │
                        │                                                                    │
                        │  Aprovação: approve / reject por sugestão                          │
                        │  Patch Engine: valida hash + trecho original → aplica só APPROVED  │
                        │  Export: ZIP da versão com os patches aprovados                    │
                        └────────────────────────────────────────────────────────────────────┘
                              DB: SQLite (dev) / PostgreSQL (prod) via SQLAlchemy
```

## 2. Fluxo principal (decisões fechadas)

1. Usuário cria um **Projeto** e envia um **ZIP** → cria-se uma **Versão** (`v1`, `v2`, …).
2. **A análise dispara automaticamente em todo upload** (sem botão). Status da versão:
   `uploaded → extracting → analyzing → ready | failed`.
3. Na `v1` analisa-se o projeto inteiro; da `v2` em diante o **Diff Engine** compara por hash SHA-256 e
   a IA analisa **somente arquivos adicionados/modificados** (o resto é herdado).
4. Cada sugestão nasce `pending`. O usuário **aprova ou rejeita cada uma individualmente**
   (também é possível desfazer: `approved/rejected → pending`).
5. **Export** gera um ZIP com a versão + apenas as sugestões `approved` aplicadas. Sugestões cujo arquivo
   mudou (hash diferente) ou cujo trecho original não é mais encontrado/é ambíguo são marcadas
   `stale` e **não são aplicadas** — nunca é feito merge "no escuro".
6. Sugestões rejeitadas de uma versão anterior não reaparecem como pendentes se o trecho for idêntico
   (impressão digital `fingerprint` = arquivo + regra + trecho).
7. A aba **Dicas da Infinity** apresenta o resumo do código analisado, problemas encontrados e
   recomendações consultivas geradas pela IA. Dicas não são patches e nunca alteram o código.

## 3. Módulos (`backend/app/`)

| Módulo | Responsabilidade |
|---|---|
| `core/config.py` | Configuração via env (provedor de IA, limites, banco). |
| `db/` | Engine, sessão, modelos SQLAlchemy. |
| `models` | `Project`, `Version`, `FileRecord`, `Suggestion`, `ValidationRun`. |
| `services/storage.py` | Extração segura de ZIP (limites, Zip Slip, symlinks), exclusão de segredos. |
| `services/diff.py` | Diff por hash entre versões. |
| `services/static_analyzer.py` | AST Python + regras regex multi-linguagem (segredos, `eval`, `except:` …). |
| `services/ai/` | `base.py` (contrato), `openai_provider.py` (OpenAI/compatível), `mock_provider.py` (offline). |
| `services/pipeline.py` | Orquestra extract → diff → static → IA → persistência. |
| `services/patch.py` | Aplica sugestões aprovadas com validação de hash e trecho. |
| `services/validator.py` | Sintaxe Python/JSON, análise estática de segurança, execução de pytest isolada e histórico. |
| `api/v1/endpoints/` | `health`, `projects`, `versions`, `suggestions`. |

## 4. Modelo de dados

- **Project**: id, name, description, created_at
- **Version**: id, project_id, number, filename, status, error, stats(JSON: added/modified/removed/unchanged), created_at
- **FileRecord**: id, version_id, path, sha256, size, language, change (`added|modified|unchanged`)
- **Suggestion**: id, version_id, file_path, source_hash, source (`static|ai`), rule, category
  (`bug|security|quality|performance|style`), severity (`info|low|medium|high|critical`), title, explanation, 
  line_start, line_end, original, replacement (nullable = apenas alerta), status
  (`pending|approved|rejected|stale`), fingerprint, decided_at

## 5. API (`/api/v1`)

| Método | Rota | Descrição |
|---|---|---|
| GET | `/health` | Saúde + provedor de IA ativo |
| POST/GET | `/projects` | Criar / listar |
| GET/DELETE | `/projects/{id}` | Detalhe / remover |
| POST | `/projects/{id}/versions` | Upload ZIP (multipart) → dispara análise |
| GET | `/projects/{id}/versions` | Histórico |
| GET | `/versions/{id}` | Status, estatísticas, arquivos |
| GET | `/versions/{id}/suggestions?status=&severity=&file=` | Sugestões |
| POST | `/suggestions/{id}/approve` · `/reject` · `/reset` | Decisão individual |
| GET | `/versions/{id}/export` | ZIP liberado apenas após validação correspondente |
| POST | `/versions/{id}/validate` | Valida versão com correções aprovadas |
| GET | `/versions/{id}/validations` | Histórico de execução do Validator |

## 6. Provedor de IA

Contrato único `AIProvider.review_file(path, language, content, static_findings) -> list[AISuggestion]`.
- `LLM_PROVIDER=openai` (padrão se houver `OPENAI_API_KEY`): API compatível com OpenAI
  (`OPENAI_BASE_URL` permite outros provedores). Resposta em JSON estrito, validada com Pydantic.
- `LLM_PROVIDER=mock`: sem rede; usa só análise estática (dev e testes).
- A chave existe **apenas no backend**. Conteúdo enviado à IA exclui segredos e arquivos binários/grandes.

## 7. Segurança (cumprindo `docs/security.md`)

Limites de ZIP (tamanho, nº de arquivos, total descompactado, razão de compressão), bloqueio de Zip Slip e
symlinks, `.env`/chaves/credenciais ignorados e nunca enviados à IA, patches só com hash e trecho originais
conferidos. Testes Python rodam somente no container Docker restrito descrito em `docs/security.md`; sem
Docker/imagem/suíte compatível, o relatório fica bloqueado e não permite exportar.

## 8. Frontend (`frontend/src/`)

Vite + React + TypeScript. `components/` (Logo animado, badges, diff), `features/projects|versions|approvals`,
`pages/`, `services/api.ts`, `hooks/`. Identidade: símbolo do infinito azul com animação de fluxo contínuo.

## 9. Roadmap

- **Fase 1 (esta entrega)**: análise por upload, revisão, Infinity Validator, histórico e integração ao Infinity Score.
- Fase 2: PostgreSQL + Alembic, Celery/Redis, autenticação, múltiplos usuários.
- Fase 3: executores sandbox para mais linguagens (tree-sitter), PR automático via Git.
