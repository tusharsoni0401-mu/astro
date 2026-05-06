# Deploy ASTRO backend to Render

Render hosts the FastAPI backend (the agent loop + MiMo API client). Your
MiMo API key lives in Render's encrypted environment variables — never in
git, never in the browser.

**Deploy this first** — the Netlify frontend needs your Render URL before
it can be deployed.

---

## What lives in this folder

| File | Purpose |
|---|---|
| `render.yaml` | Render IaC config — defines the web service, env vars, build & start commands |
| `runtime.txt` | Pins Python version (3.11.9) |
| `Procfile` | Backup process declaration if not using `render.yaml` |

---

## One-time setup

### 1. Push the repo to GitHub

```bash
git init
git add .
git commit -m "Initial commit"
gh repo create astro --public --source=. --push
```

### 2. Place `render.yaml` at the repo root

Render reads `render.yaml` from the repository root, not subfolders.

```powershell
Copy-Item render/render.yaml render.yaml
git add render.yaml
git commit -m "Add Render blueprint"
git push
```

### 3. Create the service on Render

1. Go to https://dashboard.render.com → "New +" → "Blueprint".
2. Connect your GitHub repo.
3. Render reads `render.yaml` and shows a preview of the service it'll create.
4. Click "Apply".

### 4. Set the secret env vars

Render prompts you for any env var with `sync: false` during blueprint apply.
Fill these in:

| Key | Value |
|---|---|
| `MIMO_API_KEY` | `sk-...` (your real Xiaomi key) |
| `ALLOWED_ORIGINS` | `https://astro-tushar.netlify.app` (set after Netlify deploy) |

**Important:** `ALLOWED_ORIGINS` must exactly match your Netlify URL with no trailing slash. After deploying the Netlify frontend, come back and update this value.

### 5. Deploy

Render auto-builds and starts. First deploy takes ~3–5 min.
Once you see "Live", grab your URL — it'll look like `https://astro-backend.onrender.com`.

---

## Verify the backend works

Open these in a browser:

| URL | Expected |
|---|---|
| `https://astro-backend.onrender.com/health` | `{"status":"ok"}` |
| `https://astro-backend.onrender.com/api/quota` | `{"limit":5,"remaining":5,"window_hours":24}` |
| `https://astro-backend.onrender.com/test-mimo` | `404 Not Found` (gated in production — this is correct) |

If `/health` returns 200, you're good. Pass the URL to Netlify (`BACKEND_URL`).

---

## How the production env differs from local

The `render.yaml` sets these:

| Var | Value | Effect |
|---|---|---|
| `ENV` | `production` | Hides `/test-mimo`, sanitizes error messages |
| `RATE_LIMIT_PER_DAY` | `5` | Caps each visitor at 5 questions/24h |
| `ALLOWED_ORIGINS` | your Netlify URL | Only your frontend can fetch from this backend |
| `TRUST_FORWARDED_FOR` | `true` | Honors Render's `X-Forwarded-For` header so rate limit sees real IPs |

---

## Cold starts (free tier)

Free-tier Render services sleep after ~15 min of inactivity. The next
visitor wakes them up — that takes ~30 seconds.

**Mitigations:**
1. **UptimeRobot** (free) — pings `/health` every 5 min so the service stays warm. https://uptimerobot.com
2. **Upgrade to Starter** ($7/mo) — no sleep, instant response.

---

## Watching logs

Render dashboard → your service → **Logs** tab. Useful patterns to grep for:

- `INFO: 127.0.0.1:0 - "POST /api/ask` → request landed
- `429` → someone hit the rate limit
- `502` → MiMo API error (key invalid, model wrong, network blip)
- `RuntimeError: Clone timed out` → someone tried to clone too big a repo

---

## Updating the backend

Push to the branch defined in `render.yaml` (default `main`) — Render auto-deploys.
First deploys after a code change usually take 2–3 min.

---

## Disabling the rate limit temporarily

If you need to demo without the cap, in the Render dashboard set
`RATE_LIMIT_PER_DAY=0` and click "Manual Deploy → Clear build cache & deploy".
Don't forget to put it back to 5 afterward.
