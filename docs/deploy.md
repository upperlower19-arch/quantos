# Deploying QuantOS

## Local (recommended — full stack with Ollama)

```bash
make up                  # Start everything
make install-autostart   # Auto-start on Mac login
make status              # Health check
make down                # Stop containers
```

**URLs:** Web http://localhost:3000 · API http://localhost:8000

## Vercel (frontend only)

The API requires PostgreSQL, Redis, and optionally Ollama — host it separately (Railway, Fly.io, or local).

1. Push repo to GitHub
2. Import `web/` as a Vercel project (Root Directory: `web`)
3. Set environment variable:
   - `NEXT_PUBLIC_API_URL` = your public API URL (e.g. `https://quantos-api.railway.app`)
4. Deploy

```bash
cd web
vercel login
vercel --prod
```

## Docker (production-like)

```bash
docker compose up -d --build
```

Ollama runs on the host; the API container reaches it via `host.docker.internal:11434`.
