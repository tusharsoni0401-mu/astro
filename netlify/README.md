# Deploy ASTRO frontend to Netlify

Netlify hosts the static frontend (`frontend/index.html`). At build time the
`BACKEND_URL` env var is injected into a `<meta>` tag so the deployed site
calls your Render backend instead of localhost.

**Deploy the backend (Render) first** — you need its URL before you can
deploy the frontend. See [`../render/README.md`](../render/README.md).

---

## What lives in this folder

| File | Purpose |
|---|---|
| `netlify.toml` | Build + publish + cache config |
| `build.py` | Copies `frontend/index.html` into `dist/`, injects `BACKEND_URL` |
| `_headers` | Security headers (CSP, X-Frame-Options, HSTS, etc.) |
| `_redirects` | SPA fallback — unknown routes serve `index.html` |
| `dist/` | Build output (created by `build.py`, gitignored, this is what Netlify publishes) |

---

## One-time setup

### 1. Push the repo to GitHub

```bash
git init
git add .
git commit -m "Initial commit"
gh repo create astro --public --source=. --push
```

### 2. Create the Netlify site

Two ways:

**A) Via the dashboard (easiest)**
1. Go to https://app.netlify.com → "Add new site" → "Import an existing project".
2. Connect your GitHub repo.
3. **Base directory:** `netlify`
4. **Build command:** `python build.py`
5. **Publish directory:** `netlify/dist`
6. Click "Deploy site" — it'll fail the first time because `BACKEND_URL` isn't set yet. Continue to step 3.

**B) Via the Netlify CLI**
```bash
npm install -g netlify-cli
netlify login
netlify init
# Answer prompts; pick "create new site" if asked.
```

### 3. Set environment variables

In Netlify dashboard → **Site settings → Environment variables → Add a variable**:

| Key | Value |
|---|---|
| `BACKEND_URL` | `https://astro-backend.onrender.com` (your actual Render URL) |

Then **Deploys → Trigger deploy → Deploy site**. The build should now succeed.

### 4. Update Render's `ALLOWED_ORIGINS`

Once Netlify gives you a URL like `https://astro-tushar.netlify.app`,
go to your Render dashboard and update the `ALLOWED_ORIGINS` env var on
the backend service to that exact URL. Without this, browsers block the
fetch with a CORS error.

---

## Verifying the deploy

1. Visit `https://your-site.netlify.app`.
2. Open the browser dev console → Network tab.
3. The status dot should turn **cyan** within ~30s (cold start) or instantly (warm).
4. Send a question — the request should go to your Render URL, not localhost.

If you see "TRANSMISSION FAILED · check backend logs":

| Symptom | Likely cause |
|---|---|
| `CORS error` in console | `ALLOWED_ORIGINS` on Render doesn't include the Netlify URL |
| Request takes ~30s, then works | Render free-tier cold start (normal) |
| 429 every time | Rate limit hit. Disable on Render with `RATE_LIMIT_PER_DAY=0` or wait 24h |
| 502 immediately | Render service is sleeping or crashed. Check Render logs |

---

## Local build test

Before pushing to Netlify, verify the build works locally:

```powershell
$env:BACKEND_URL = "https://astro-backend.onrender.com"
python netlify/build.py
```

Open `netlify/dist/index.html` in your browser. View source on `<meta name="astro-api-base">` — it should have your backend URL.

---

## Updating the deploy

Push to your default branch — Netlify auto-redeploys.
