# Building Your First AI Agent: ASTRO — Codebase Navigator

*A space-themed local web app powered by **Xiaomi MiMo-V2.5-Pro**, built front-end first.*

---

## 0. The big picture

You're building **ASTRO**, a small local web app that lets you point at any code repository on your computer and ask it questions through a slick space-themed UI. Behind the scenes:

- **Frontend** — a single HTML file with embedded CSS + JS, opened in your browser. Already built (see `frontend/index.html`).
- **Backend** — a small Python FastAPI server running on `localhost:8000`. It owns the agent loop and talks to MiMo.
- **Brain** — Xiaomi MiMo-V2.5-Pro, accessed via its OpenAI-compatible API.
- **Tools** — four Python functions (`list_files`, `find_files`, `search_code`, `read_file`) that let MiMo explore the repo.

You'll run everything on your own machine. Nothing leaves your computer except the chat messages MiMo sees.

---

## 1. Why MiMo-V2.5-Pro is a great pick

- **1.02T-parameter MoE**, 42B active, **1M-token context**, MIT-licensed.
- **Purpose-built for agents.** Xiaomi tuned it for long, multi-step tool-calling — they've shown trajectories with 1000+ tool calls. Most LLMs claim "agent capabilities"; MiMo actually delivers.
- **Cheap and efficient:** ~$1 / 1M input, ~$3 / 1M output (256K context). Uses 40–60% fewer tokens than Opus 4.6 / Gemini 3.1 Pro / GPT-5.4 on equivalent agentic benchmarks.
- **OpenAI-compatible API**, so we use the standard `openai` Python library and just point its `base_url` at MiMo. Same code would run against any compatible provider — that's a senior-engineer-level portability win.

**Tradeoff:** there is no "MiMo Agent SDK" the way there is a Claude Agent SDK. We write the ~40-line agent loop ourselves, which is actually the better choice for learning.

---

## 2. The mental model

Every agent is this loop:

```
USER QUESTION (from the frontend)
        |
        v
[ FastAPI receives it, kicks off agent loop ]
        |
        v
[ MiMo reads question + list of tools available ]
        |
        v
MiMo picks: "call search_code with regex 'login|auth'"
        |
        v
[ Backend executes the Python function on local files ]
        |
        v
[ Result sent back to MiMo as a tool-result message ]
        |
        v
Loop until MiMo says: "I have enough — here's the answer"
        |
        v
[ Backend streams answer back to frontend over WebSocket / SSE ]
        |
        v
ASTRO shows the answer + the tool calls it made
```

The four tools, written by you as plain Python functions:

| Tool | Purpose |
|------|--------|
| `list_files(rel_path)` | List contents of a directory, respecting `.gitignore` |
| `find_files(glob_pattern)` | Find files by pattern, e.g. `**/*.py` |
| `search_code(pattern, file_glob)` | Regex grep over file contents |
| `read_file(rel_path, start, end)` | Read a file (or slice) with line numbers prefixed |

These are exposed to MiMo as OpenAI-style function definitions. MiMo decides which to call; your loop runs them and feeds results back.

---

## 3. Architecture diagram

```
   YOUR BROWSER (http://localhost:8000)
   ┌─────────────────────────────────┐
   │  ASTRO frontend  (index.html)   │
   │  - chat UI, space theme         │
   │  - sends queries to backend     │
   │  - renders tool-call telemetry  │
   └────────────┬────────────────────┘
                │ HTTP / WebSocket
                ▼
   ┌─────────────────────────────────┐
   │  FastAPI server (server.py)     │
   │  - serves index.html            │
   │  - /api/ask endpoint            │
   │  - hosts the agent loop         │
   └────────┬────────────────┬───────┘
            │                │
            ▼                ▼
   ┌──────────────┐    ┌──────────────────┐
   │ Local files  │    │ Xiaomi MiMo API  │
   │ (your repo)  │    │ (mimo-v2.5-pro)  │
   └──────────────┘    └──────────────────┘
```

No frameworks beyond FastAPI + the `openai` library. No build step. No JS bundler. Beautifully transparent.

---

## 4. Phases & time estimate

| Phase | Goal | Status | Time |
|-------|------|--------|------|
| 0 | Setup: Python 3.10+, MiMo API key, project folder | TODO | 30 min |
| 1 | **Frontend prototype** — space-themed UI with mock responses | ✅ **DONE** | — |
| 2 | Backend hello-world: FastAPI server + first MiMo call | TODO | 30 min |
| 3 | Write the four tools as standalone Python functions | TODO | 45 min |
| 4 | Wire the agent loop into a `/api/ask` endpoint | TODO | 60 min |
| 5 | Connect frontend to live backend (replace mock) | TODO | 30 min |
| 6 | Polish: streaming, errors, citations, max-turns guard | TODO | 60 min |

**Total remaining: ~4 hours of focused work.**

---

## 5. The frontend (already built)

Open `frontend/index.html` in your browser right now to see it. What you'll see:

- An animated starfield with three parallax layers and slow drift.
- Subtle nebula gradients in cyan, purple, and magenta.
- Glassmorphic chat panel with a scan-line accent.
- Pulsing logo with cyan glow ring.
- "TARGET" bar at the top where you'll set the repo path.
- Status dot showing "BACKEND OFFLINE · MOCK MODE" (turns green when your backend runs).
- Mock agent that echoes your input and rotates through three canned responses with fake tool calls.
- Glowing send button with a cyan-to-purple gradient.

**Try it:** type a question, hit Enter. You'll see tool-call telemetry stream in, then a final answer. None of it is real yet — it's all canned mock data. That's intentional. We'll wire the real backend in Phases 2–5.

The frontend already polls `http://localhost:8000/health` every 5 seconds. The moment your backend is alive, the status dot turns cyan and the label flips to "BACKEND ONLINE · LIVE MODE." That's how you'll know the wiring worked.

---

## 6. Phase 0 — Setup checklist

1. **Install Python 3.10 or newer.** python.org → installer → check "Add Python to PATH."
2. **Get a Xiaomi MiMo API key.** Sign up at `mimo.mi.com`. Top up ~$5 — that easily covers the whole project.
3. **Note the API base URL** from MiMo's docs (something like `https://api.mimo.mi.com/v1`). Verify on the page where you got your key.
4. **Confirm Claude Code works.** Open a terminal, type `claude` — verify it launches.
5. **Pick a project folder**, e.g., `C:\Users\maalik\projects\astro`. Create it.
6. **Move the frontend into that folder.** Copy `frontend/index.html` from this output folder into your project's `frontend/` subdirectory.
7. **Clone a small test repo** to point ASTRO at later. For example:
   ```
   git clone https://github.com/psf/requests.git
   ```

---

## 7. The five prompts to feed Claude Code

Run these in order. Each is self-contained.

### Prompt 1 — Backend bootstrap

```
I'm building "ASTRO" — a local web app where a Python FastAPI backend
hosts an AI agent powered by Xiaomi MiMo-V2.5-Pro. The frontend is
already done as frontend/index.html. I have almost no coding
experience — explain what you're doing as you go.

Please do the following inside this folder:

1. Create a virtual environment (.venv) and a requirements.txt pinning
   the latest versions of:
     - fastapi
     - uvicorn[standard]
     - openai
     - python-dotenv
     - pathspec   (for .gitignore parsing)
2. Install the dependencies into the venv.
3. Create .env.example with placeholders:
     MIMO_API_KEY=your-key-here
     MIMO_BASE_URL=https://api.mimo.mi.com/v1
     MIMO_MODEL=mimo-v2.5-pro
   And a .gitignore that excludes .venv and .env.
4. Create a project layout like this:
     /
     ├── frontend/index.html   (already exists, do not modify)
     ├── backend/
     │   ├── __init__.py
     │   ├── server.py         (empty for now)
     │   ├── tools.py          (empty for now)
     │   └── agent.py          (empty for now)
     ├── .env.example
     ├── .gitignore
     ├── requirements.txt
     └── README.md             (placeholder)
5. Verify the install by running:
     python -c "import fastapi, openai; print(fastapi.__version__, openai.__version__)"

After you finish, give me the exact terminal commands I need on Windows
to (a) activate the venv, (b) create my own .env file with my real
MiMo API key.
```

> **What this teaches you:** project structure, virtual environments, separation of concerns (frontend / backend / tools / agent in different files).

---

### Prompt 2 — Backend hello-world: FastAPI + first MiMo call

After Prompt 1 finishes and you've put your real API key in `.env`:

```
Now let's verify the backend can serve the frontend AND talk to MiMo.

Update backend/server.py:

1. Create a FastAPI app.
2. Mount the frontend folder as a static directory at "/" so visiting
   http://localhost:8000 loads frontend/index.html.
3. Add CORS middleware permissive to localhost (so the frontend's fetch
   works during dev).
4. Add a GET /health endpoint that returns {"status": "ok"}.
   (The frontend polls this every 5 seconds — when it returns 200, the
   status dot turns from red to cyan.)
5. Add a GET /test-mimo endpoint that:
   - reads MIMO_API_KEY, MIMO_BASE_URL, MIMO_MODEL from env (use python-dotenv)
   - creates an OpenAI client (the standard openai library) with
     base_url=MIMO_BASE_URL and api_key=MIMO_API_KEY
   - sends a tiny chat completion: "Reply with one sentence introducing yourself."
   - returns the model's reply as JSON: {"reply": "..."}.

Then tell me the command to run the server (uvicorn) and the two URLs
to test in my browser:
  http://localhost:8000           → should load ASTRO
  http://localhost:8000/test-mimo → should return MiMo's reply

After both work, the frontend's status dot should turn cyan with
"BACKEND ONLINE · LIVE MODE".
```

> **What this teaches you:** FastAPI basics, static file serving, env-var loading, the OpenAI-client pattern with a non-OpenAI base URL. Don't move on until both URLs work.

---

### Prompt 3 — Write the four tools

```
Open backend/tools.py and write four Python functions, all scoped to a
CODEBASE_ROOT path passed as an argument. Don't wire them into the
agent yet — just write the functions and a simple test block at the
bottom.

1. list_files(root: Path, rel_path: str = ".") -> list[str]
   Lists files and subfolders directly under root/rel_path.
   Respects .gitignore using pathspec. Returns paths relative to root.

2. find_files(root: Path, glob_pattern: str) -> list[str]
   Recursive glob (e.g., "**/*.py"). Skips .gitignored files.

3. search_code(root: Path, pattern: str, file_glob: str = "**/*") -> list[dict]
   Regex-searches file contents. Returns up to 50 matches as
   {"path": ..., "line": ..., "text": ...}. Skip binaries and
   .gitignored files.

4. read_file(root: Path, rel_path: str, start_line: int = 1,
             end_line: int | None = None) -> str
   Returns text with line numbers prefixed (so MiMo can cite reliably).
   If file is over 2000 lines and end_line is None, return only the
   first 200 lines and append a note saying so.

After writing, run an `if __name__ == "__main__":` block that exercises
each function on a real folder and prints the output, so I can visually
confirm they behave correctly.
```

> **What this teaches you:** these are *your* tools — every line is auditable. The three things that matter in tool design: (a) bounded result sizes, (b) line-numbered output for citations, (c) failing safely on bad inputs. All three are baked into the spec.

---

### Prompt 4 — Wire the agent loop into FastAPI

```
Now connect everything. Open backend/agent.py and write the agent loop;
then in backend/server.py expose it via a POST /api/ask endpoint.

In agent.py:

1. Convert the four tool functions in tools.py into OpenAI tool/function
   definitions (JSON schema). Use clear descriptions — MiMo relies on
   these to pick which tool to call.

2. Write run_agent(question, codebase_root, max_turns=15) that:

   - builds messages = [system_prompt, user_question]
   - loops up to max_turns:
       resp = client.chat.completions.create(
           model=MIMO_MODEL,
           messages=messages,
           tools=TOOLS,
           tool_choice="auto",
       )
       msg = resp.choices[0].message
       messages.append(msg)
       if not msg.tool_calls:
           return {"answer": msg.content, "trace": trace}
       for call in msg.tool_calls:
           result = dispatch_tool(call, codebase_root)
           trace.append({...})
           messages.append({
               "role": "tool",
               "tool_call_id": call.id,
               "content": json.dumps(result)[:8000],   # cap result size
           })
     If max_turns hit: return {"answer": "...max turns reached", "trace": trace}.

3. SYSTEM_PROMPT:
   "You are ASTRO, a senior software engineer helping the user
   understand a codebase rooted at {root}. Use find_files / list_files
   to discover structure, search_code to find symbols and patterns,
   read_file to inspect specific lines. Always cite file paths and line
   numbers in your final answer. Quote short snippets only when they
   help. If you cannot find something, say so honestly. Prefer reading
   source files over README files when the question is about behavior."

In server.py:

4. Add POST /api/ask that accepts JSON {"question": "...", "target": "C:\\path\\..."},
   calls run_agent, and returns {"answer": "...", "trace": [...]}.

5. The "trace" is a list of {"tool": "...", "args": {...}} entries —
   the frontend will render these as the cyan tool-call telemetry rows.

Walk me through the changes after making them. Then tell me how to test
with curl or the browser dev console.
```

> **What this teaches you:** the loop. ~40 lines of Python. Every fancy agent paper (ReAct, Reflexion, planner-executor, tree-of-thought) is a variation on this exact pattern.

---

### Prompt 5 — Connect frontend to live backend

```
Open frontend/index.html. The mock-response code is the `send()`
function near the bottom of the <script> block. Replace its mock
behavior with a real fetch to the backend.

Specifically:

1. Read the target path from #targetInput.
2. POST to http://localhost:8000/api/ask with JSON body
   {"question": <user text>, "target": <target path>}.
3. While waiting, show the typing indicator (already in the code).
4. When the response arrives:
   - For each entry in response.trace, addMsg('tool', ...) like the
     mock does today, with the format `tool_name(args) → result_summary`.
   - Then addMsg('agent', response.answer) — interpret <code>...</code>,
     <strong>...</strong> if MiMo emits markdown (use a tiny markdown
     converter like a regex pass for backticks and **bold**, OR just
     escape HTML and leave it plain — your call, simpler is fine).
5. On error (network fail, 500, etc.), show a system message like
   "⚠ TRANSMISSION FAILED · check backend logs" instead of crashing.

Keep the look and feel of the mock — same colors, same animations.
Just swap the data source.

After this, the frontend's send() runs against MiMo for real.
```

> **What this teaches you:** the seam. Everything before this prompt was either pure frontend or pure backend. This is the wire.

---

### Prompt 6 — Evaluate, then polish

After you've actually played with ASTRO on a real repo:

```
I just used ASTRO on [describe your repo] and asked these questions.
Pasted question/answer/trace below:

[paste 3–5 examples]

For each, evaluate:
 - Is the answer correct?
 - Did it cite real file paths and line numbers (not hallucinated)?
 - Did it use tools efficiently, or thrash with many redundant calls?

Then implement the following polish:

1. Streaming: change /api/ask to /api/ask/stream using Server-Sent
   Events (SSE). Stream tool-call events and the final answer token
   by token. Update the frontend to render incrementally so the user
   sees progress in real time instead of waiting for the whole loop.
2. Friendly errors when target path doesn't exist or isn't a folder.
3. Print MAX_TURNS reached warnings clearly in the UI.
4. Add token-usage tracking — after each answer, return
   {"input_tokens": ..., "output_tokens": ..., "cost_usd": ...} from
   the API's usage field, and render it in a small footer chip in the
   frontend.
5. Add a /reset button in the UI that clears chat history (so long
   sessions don't blow context).
6. Validate target paths server-side: reject anything outside a
   user-configured ROOT_DIR (so the agent can't accidentally read
   ~/.ssh or similar).

Explain why each of these matters in real agent design.
```

> **What this teaches you:** evaluation, observability, security, UX. The difference between a toy and something you'd let other people use.

---

## 8. What "done" looks like

You launch the backend:

```
$ .venv\Scripts\activate
$ uvicorn backend.server:app --reload --port 8000
```

You open `http://localhost:8000` in your browser. The status dot turns cyan: **BACKEND ONLINE · LIVE MODE**. You set the target path to a real repo, type "where is auth handled?", and watch the chat fill in:

```
> Where is user authentication handled?

⊙ search_code("login|auth", "**/*.py") → 14 hits
⊙ read_file("auth/handlers.py", 1, 120)
⊙ read_file("auth/middleware.py", 1, 60)

Authentication lives in two files. auth/handlers.py:34 defines login_user...
```

If you can do that, you've built a working AI agent end-to-end with a UI you'd actually want to use. Be smug for ~10 minutes.

---

## 9. Pitfalls a senior engineer would warn you about

1. **Cap tool result sizes.** Notice the `[:8000]` slice in the loop. Without it, one giant `read_file` call can blow context. MiMo gives you 1M tokens; uncapped tool output still wastes money.
2. **Set `MAX_TURNS` low at first.** A buggy loop can burn dollars in minutes. 15 is a safe ceiling; lower to 5 while debugging.
3. **`.env` for keys, never hardcoded.** The single most common rookie mistake.
4. **Demand citations.** The system prompt requires file paths and line numbers. Treat any uncited answer as suspicious.
5. **Sandbox the file access.** Phase 6 step 6 — validate that `target` paths are inside an allowed root. Without this, a malicious user (or a mistyped query) could ask the agent to read `~/.ssh/id_rsa`. Even on your local machine this is a habit worth forming.
6. **Eval is the actual job.** Resist the urge to add features endlessly. Phase 6's evaluation step is what separates senior engineers from juniors.
7. **Trust MiMo's tool-calling but verify.** Xiaomi tuned MiMo specifically for long tool-call trajectories — it's genuinely strong here. But you'll still see occasional malformed regexes. Defensive `try/except` in `dispatch_tool` is mandatory.
8. **Don't open the frontend on `file://`.** It must be served by the FastAPI backend at `http://localhost:8000` so CORS and the health-check polling work.

---

## 10. What to learn next (roadmap after this works)

- **Persistent memory.** Save chat history to JSON or SQLite so ASTRO remembers earlier questions in a repo.
- **Embeddings + semantic search.** For huge repos, grep gets noisy. Voyage or BGE embeddings + FAISS / Chroma works well.
- **A custom domain-specific tool.** Add `run_tests()` that runs `pytest` and feeds output back to the agent. This is where agents get truly useful.
- **Multi-conversation UI.** Sidebar with past chats, like Cursor or ChatGPT.
- **Read Anthropic's "Building effective agents" essay.** Best taxonomy of agent patterns I know.
- **Try MCP (Model Context Protocol).** Once you're comfortable, MCP lets your agent talk to other tools (Slack, Notion, your DB) through a standard interface.
- **Compare models.** Swap `MIMO_BASE_URL` and `MIMO_MODEL` to point at a different OpenAI-compatible provider and run the same eval set. You'll learn more from one A/B test than from ten blog posts.

---

## 11. One-line summary

> An AI agent is a loop where an LLM picks tools to call until it has enough information to answer. ASTRO is that loop wrapped in a space-themed UI, with MiMo-V2.5-Pro as the brain. Everything else is decoration.

Build the loop, give MiMo good tools, demand citations, evaluate ruthlessly. That's 90% of the job.

---

*Ping back when Phase 2 returns a successful `/test-mimo` reply — that's the first real proof your backend can talk to MiMo, and it's the milestone most likely to reveal a config issue.*
