# Frontend — INFINITY AI

React + TypeScript + Vite.

```
npm install
npm run dev     # http://localhost:5173 (proxy /api -> :8000)
npm run build
```

Estrutura:
- `src/components/`: `InfinityLogo` (SVG animado), badges.
- `src/features/approvals/`: card de sugestão com diff e aprovar/rejeitar.
- `src/features/score/`: nota por versão, agora condicionada à validação das correções.
- `src/features/versions/ValidatorPanel.tsx`: Infinity Validator, relatórios e histórico.
- `src/pages/`: Projetos, Projeto (upload + versões), Versão (revisão).
- `src/services/api.ts`: cliente da API.
- `src/hooks/`: `usePolling` (acompanha o status da análise).
- `public/infinity.svg`: logo animado standalone (também usado como favicon).
