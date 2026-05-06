# PROMPTS.md — Copy-paste these into Claude Code in order

Run them one at a time. After each prompt, verify the milestone described in `README.md` before moving to the next. If something fails, paste the error back into Claude Code before continuing.

---

## ⊹ Orientation prompt (do this FIRST, before any of the numbered prompts)

```
Read PLAN.md in this folder. It describes a project called ASTRO — a
local web app with a space-themed frontend (already done at
frontend/index.html) and a Python FastAPI backend you'll help me build.
I have almost no coding experience, so explain what you're doing as you
go. After reading, confirm you understand the architecture, then wait
for my next instruction.
```

---

## ⊹ Prompt 1 — Backend bootstrap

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

**Verify before moving on:** the file structure exists, dependencies installed, you've put your real MiMo API key in `.env`.

---

## ⊹ Prompt 2 — Backend hello-world: FastAPI + first MiMo call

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

**Verify before moving on:** the ASTRO UI loads at `http://localhost:8000`, the status dot is cyan, and `/test-mimo` returns a real one-sentence intro from MiMo.

---

## ⊹ Prompt 3 — Write the four tools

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

**Verify before moving on:** running `python backend/tools.py` prints reasonable output for each of the four functions on a test repo.

---

## ⊹ Prompt 4 — Wire the agent loop into FastAPI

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

**Verify before moving on:** a curl request to `POST /api/ask` against a real local repo returns a sensible answer with a trace of tool calls.

---

## ⊹ Prompt 5 — Connect frontend to live backend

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

**Verify before moving on:** type a real question into ASTRO, see real tool calls stream in, get a real answer about your repo.

---

## ⊹ Prompt 6 — Evaluate, then polish

> ⚠ Do not run this until you've actually used ASTRO on a real repo. The first half of this prompt requires you to paste real Q&A examples.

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

**Verify before moving on:** ASTRO streams answers token-by-token, shows cost per turn, refuses out-of-scope target paths, and has a reset button that works.

---

## ⊹ Bonus prompt — When something goes wrong

When (not if) something errors out, this is the most useful prompt to paste:

```
I just ran [the command you ran] and got this error:

[paste the full error including stack trace]

Diagnose what's wrong, then fix it. Walk me through the fix so I
understand what went wrong, not just what to change.
```

That's the agent-engineer mindset in one prompt: don't just fix it, understand it.
