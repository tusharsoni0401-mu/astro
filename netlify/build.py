"""Netlify build step.

Copies ../frontend/index.html into ./dist/ with the API base URL injected
into the <meta name="astro-api-base"> tag, and copies the _headers and
_redirects files alongside it.

Set BACKEND_URL via Netlify's environment variables panel, e.g.:
    BACKEND_URL=https://astro-backend.onrender.com

Run locally with:
    BACKEND_URL=https://astro-backend.onrender.com python netlify/build.py
"""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

NETLIFY_DIR = Path(__file__).resolve().parent
ROOT = NETLIFY_DIR.parent
SRC_HTML = ROOT / "frontend" / "index.html"
OUT_DIR = NETLIFY_DIR / "dist"

BACKEND_URL = os.environ.get("BACKEND_URL", "").strip().rstrip("/")
if not BACKEND_URL:
    print("ERROR: BACKEND_URL env var is required.", file=sys.stderr)
    print("Set it in Netlify → Site settings → Environment variables.", file=sys.stderr)
    print('Example: BACKEND_URL=https://astro-backend.onrender.com', file=sys.stderr)
    sys.exit(1)

if not BACKEND_URL.startswith(("http://", "https://")):
    print(f"ERROR: BACKEND_URL must be an absolute URL, got: {BACKEND_URL!r}", file=sys.stderr)
    sys.exit(1)

OUT_DIR.mkdir(parents=True, exist_ok=True)

# Inject backend URL into the meta tag
html = SRC_HTML.read_text(encoding="utf-8")
needle = '<meta name="astro-api-base" content="">'
replacement = f'<meta name="astro-api-base" content="{BACKEND_URL}">'

if needle not in html:
    print(f"ERROR: meta tag not found in {SRC_HTML}", file=sys.stderr)
    print("       Frontend must contain: " + needle, file=sys.stderr)
    sys.exit(1)

html = html.replace(needle, replacement)
(OUT_DIR / "index.html").write_text(html, encoding="utf-8")

# Copy security headers + redirects
for fname in ("_headers", "_redirects"):
    src = NETLIFY_DIR / fname
    if src.exists():
        shutil.copy(src, OUT_DIR / fname)

print(f"OK  built  {OUT_DIR}")
print(f"    backend URL injected: {BACKEND_URL}")
