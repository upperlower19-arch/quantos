# QuantOS Web — AI Research Operating System UI

Next.js frontend for QuantOS. Connects to the FastAPI backend — **no placeholder data**.

## Run

```bash
# Terminal 1 — API (from project root)
uvicorn quantos.main:app --reload --port 8000

# Terminal 2 — UI
cd web
npm run dev
```

Open http://localhost:3000

## Architecture

- **Home** — Morning briefing from `GET /api/v1/briefing` (real aggregated data)
- **Markets** — Live regime + equities from Polygon/yfinance backend
- **Research Lab** — Experiments from PostgreSQL
- **Developer Console** — System status, health, agents
- **Command Palette** — `⌘K` navigation and actions

Workspaces marked NOT AVAILABLE expose missing backend capabilities explicitly.

## Stack

Next.js 15 · TypeScript · Tailwind · TanStack Query · Zustand · cmdk · Framer Motion · React Flow · Recharts
