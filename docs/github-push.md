# Push QuantOS to GitHub

Repo: https://github.com/upperlower19-arch/quantos

## Step 1 — Create a token (one time)

1. Open https://github.com/settings/tokens/new
2. Note: `QuantOS deploy`
3. Expiration: 90 days (or your preference)
4. Scopes: check **`repo`** (full control of private repositories)
5. Click **Generate token**
6. Copy the token (`ghp_...`) — you only see it once

## Step 2 — Authenticate (pick one)

### Option A — GitHub CLI (recommended)

```bash
cd ~/quantos
gh auth login
```

Choose:
- GitHub.com
- HTTPS
- **Paste an authentication token**
- Paste your `ghp_...` token

### Option B — Git only

```bash
cd ~/quantos
git push -u origin main
```

When prompted:
- **Username:** `upperlower19-arch`
- **Password:** paste your `ghp_...` token (not your GitHub password)

## Step 3 — Connect Vercel to GitHub

After push succeeds:

1. Open https://vercel.com/melakus-projects-7190551e/quantos/settings/git
2. Connect repository `upperlower19-arch/quantos`
3. **Root Directory:** `web`
4. **Environment Variables** (Production + Preview):
   - `API_URL` = your public API URL (see below)

## Step 4 — Redeploy

```bash
cd ~/quantos/web
vercel --prod --yes
```

Or push to `main` and Vercel auto-deploys.

---

**Why the old deploy showed a blank v0 page:** Vercel was deploying the v0 starter (2 routes), not this repo. After GitHub connect + root `web`, you'll get all 18 routes (Home, Assistant, Agents, etc.).

**API note:** `API_URL` cannot be `localhost` for the public site. Run `make up` locally and use a tunnel, or host the API on Railway/Fly.io later.
