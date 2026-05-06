# ASTRO — Hand-off package for Claude Code

This folder is the project starter for **ASTRO**, a local space-themed web app that lets you ask questions about any code repo on your computer. The brain is **Xiaomi MiMo-V2.5-Pro**.

---

## What's in this folder

| File / folder | Purpose |
|---|---|
| `PLAN.md` | The full build plan. Architecture, phases, pitfalls, roadmap. **Read this first.** |
| `PROMPTS.md` | The six prompts to feed Claude Code, in order. Copy-paste ready. |
| `frontend/index.html` | The complete space-themed UI. Already working with mock responses. **Do not modify** until Phase 5. |

---

## How to use this with Claude Code

### Step 1 — Pick a project home on your computer

Create an empty folder where ASTRO will live, e.g.:

```
C:\Users\maalik\projects\astro
```

### Step 2 — Copy this folder's contents into it

Copy `PLAN.md`, `PROMPTS.md`, and the entire `frontend/` directory into your project folder. After this step your project folder should contain:

```
astro/
├── PLAN.md
├── PROMPTS.md
└── frontend/
    └── index.html
```

### Step 3 — Open Claude Code in that folder

Open a terminal, `cd` into the project folder, and run:

```
claude
```

### Step 4 — Orient Claude Code

Paste this short message first:

> Read `PLAN.md` in this folder. It describes a project called ASTRO — a local web app with a space-themed frontend (already done at `frontend/index.html`) and a Python FastAPI backend you'll help me build. I have almost no coding experience, so explain what you're doing as you go. After reading, confirm you understand the architecture, then wait for my next instruction.

### Step 5 — Run the prompts in order

Open `PROMPTS.md`. Copy each prompt one at a time into Claude Code. Wait for each phase to complete and verify it works before moving to the next.

The prompts are designed to be self-contained, so you can paste them as-is.

---

## Quick verification at each milestone

After **Prompt 1** (bootstrap): you should have a `.venv`, a `requirements.txt`, a `.env.example`, and the file structure described in `PLAN.md` section 7.

After **Prompt 2** (FastAPI hello-world): visiting `http://localhost:8000` loads the ASTRO UI, and the status dot at the top right turns **cyan** with the label "BACKEND ONLINE · LIVE MODE."

After **Prompt 4** (agent loop): the `/api/ask` endpoint answers real questions about a real repo when called via curl or the dev console.

After **Prompt 5** (frontend wiring): the UI works end-to-end — type a question, see real tool calls stream in, get a real answer with file citations.

If any milestone fails, paste the error into Claude Code and ask it to fix the problem before moving on.

---

## One-line summary

> An AI agent is a loop where an LLM picks tools to call until it has enough info to answer. ASTRO is that loop wrapped in a space-themed UI, with MiMo-V2.5-Pro as the brain. Build the loop, give MiMo good tools, demand citations, evaluate ruthlessly. Everything else is decoration.

Good luck.
