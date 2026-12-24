# Enterprise Playground dashboard

Next.js 16 (App Router) front end for the FastAPI backend in the repository root. It has seven tabs: Generate, Gallery, Pipeline, Data & RAG, ML Metrics, Observatory and Agent.

Stack: React 19, TypeScript 6, Tailwind CSS 4, shadcn/ui, Zustand, TanStack Query, Zod 4.

## Run

```bash
npm ci
npm run dev    # http://localhost:3000
```

`/api`, `/playground`, `/generated` and `/screenshots` are proxied to `NEXT_PUBLIC_API_URL` (default `http://localhost:8000`). See `.env.example`. Without a backend the page loads but data panels stay empty; the Embeddings view shows randomly generated demo points.

## Check

```bash
npm run typecheck
npm run lint
npm test
npm run build && npm run test:e2e   # needs: npx playwright install chromium
npm run build-storybook
```
