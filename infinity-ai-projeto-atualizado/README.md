# INFINITY AI

**Intelligent Software Evolution**  
*Your code. Beyond its limits.*

Plataforma para analisar projetos de software, identificar bugs e problemas de qualidade e propor melhorias com IA. **Nenhuma alteração é aplicada sem aprovação individual do usuário.**

## Como funciona

1. Crie um projeto e envie um **ZIP** (cada novo ZIP vira uma versão: v1, v2…).
2. A análise (estática + IA) roda **automaticamente** a cada upload; da v2 em diante só os arquivos novos/alterados.
3. Cada sugestão aparece como diff. Você **aprova ou rejeita uma a uma**.
4. Abra **Infinity Validator** na tela da versão para verificar sintaxe, segurança e testes isolados.
5. **Exporte** o ZIP apenas após validação aprovada; decisões novas de aprovação invalidam esse resultado.
6. Em **Nota de qualidade**, as correções aprovadas só elevam a nota depois da validação. **Dicas da Infinity** mantém o resumo do código e as recomendações consultivas.

Arquitetura completa: [`docs/architecture.md`](docs/architecture.md) · Segurança: [`docs/security.md`](docs/security.md)

## Estrutura

- `backend/`: FastAPI + SQLAlchemy (SQLite em dev).
- `frontend/`: React + TypeScript + Vite (logo do infinito animado).
- `docs/`: arquitetura e segurança.

## Requisitos

Python 3.11+, Node.js 20+ e Docker para executar testes dos projetos enviados.

## Backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy ..\.env.example .env     # opcional: defina OPENAI_API_KEY
uvicorn app.main:app --reload
```

API: `http://127.0.0.1:8000` · Docs: `/docs` · Saúde: `/api/v1/health`

Sem `OPENAI_API_KEY` o sistema usa o provedor `mock` (apenas análise estática, sem dicas geradas por IA). Para outro provedor compatível com OpenAI, defina `OPENAI_BASE_URL` e `OPENAI_MODEL`.

### Infinity Validator

Para construir a imagem local de testes: `docker build -t infinity-validator:python311-pytest -f backend/validator/Dockerfile backend/validator`. A imagem padrão tem pytest; dependências específicas do projeto devem ser pré-instaladas numa imagem customizada auditada. Durante os testes, Docker não recebe rede e monta o projeto corrigido somente para leitura, com limites de memória, CPU, PIDs e tempo. Ausência de Docker, imagem, testes Python ou suporte para a linguagem bloqueia validação e exportação. A checagem de sintaxe atualmente cobre Python e JSON; segurança estática reutiliza as regras atuais do Infinity AI.

## Frontend

```powershell
cd frontend
npm install
npm run dev
```

Abra `http://localhost:5173` (o Vite encaminha `/api` para o backend na porta 8000).

## Testes

```powershell
cd backend
pytest
ruff check .
```

## Roadmap

- Fase 2: PostgreSQL + Alembic, Celery/Redis, autenticação.
- Fase 3: testes em sandbox, mais linguagens (tree-sitter), PR automático via Git.
