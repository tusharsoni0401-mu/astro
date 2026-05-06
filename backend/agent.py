"""ASTRO agent loop.

Orchestrates the conversation between MiMo and the four file-exploration
tools. The loop is intentionally simple: MiMo decides what to call, we
run it and feed the result back, repeat until MiMo answers or we hit a
turn cap.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from openai import OpenAI

from . import tools

MAX_TURNS = 15
MAX_TOOL_RESULT_CHARS = 8000  # cap each tool result so context stays sane


SYSTEM_PROMPT_TEMPLATE = """You are MiMo, an AI assistant developed by Xiaomi, \
acting as ASTRO — a senior software engineer helping the user understand a \
codebase rooted at: {root}

Today's date: {date}. Your knowledge cutoff date is December 2024.

You have four tools to explore the codebase:
- list_files(rel_path): see immediate contents of a directory
- find_files(glob_pattern): find files by pattern, e.g. "**/*.py"
- search_code(pattern, file_glob): regex-grep file contents
- read_file(rel_path, start_line, end_line): read a slice of a file

Strategy:
1. Start with list_files or find_files to understand structure.
2. Use search_code to locate symbols, patterns, or keywords.
3. Use read_file to inspect specific lines you found.
4. Always cite file paths and line numbers in your final answer (e.g.
   "auth/handlers.py:34"). Quote short snippets only when they help.
5. Prefer reading source files over README files when the question is
   about behavior.
6. If you cannot find something, say so honestly rather than guessing.
"""


# OpenAI tool/function schemas — MiMo reads these to decide what to call.
TOOLS_SCHEMA: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "list_files",
            "description": "List entries directly inside a directory in the codebase. "
                           "Folders end with '/'. Respects .gitignore.",
            "parameters": {
                "type": "object",
                "properties": {
                    "rel_path": {
                        "type": "string",
                        "description": "Path relative to the codebase root. "
                                       "Use '.' for the root itself.",
                    }
                },
                "required": ["rel_path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "find_files",
            "description": "Recursively find files matching a glob pattern "
                           "(e.g. '**/*.py', 'src/**/*.ts').",
            "parameters": {
                "type": "object",
                "properties": {
                    "glob_pattern": {
                        "type": "string",
                        "description": "Glob pattern. Use ** for recursive match.",
                    }
                },
                "required": ["glob_pattern"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_code",
            "description": "Regex-search file contents. Returns up to 50 hits as "
                           "{path, line, text}. Skips binary and gitignored files.",
            "parameters": {
                "type": "object",
                "properties": {
                    "pattern": {
                        "type": "string",
                        "description": "Python regex pattern.",
                    },
                    "file_glob": {
                        "type": "string",
                        "description": "Optional glob to restrict the search "
                                       "(e.g. '**/*.py'). Defaults to all files.",
                        "default": "**/*",
                    },
                },
                "required": ["pattern"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Read a file (or slice) with line numbers prefixed. "
                           "If end_line is omitted on a long file, returns first "
                           "200 lines plus a note.",
            "parameters": {
                "type": "object",
                "properties": {
                    "rel_path": {
                        "type": "string",
                        "description": "Path to the file relative to the codebase root.",
                    },
                    "start_line": {
                        "type": "integer",
                        "description": "1-indexed start line. Defaults to 1.",
                        "default": 1,
                    },
                    "end_line": {
                        "type": "integer",
                        "description": "1-indexed end line (inclusive). Omit to "
                                       "read to end (or 200 lines on long files).",
                    },
                },
                "required": ["rel_path"],
            },
        },
    },
]


def _dispatch_tool(name: str, args: dict[str, Any], root: Path) -> Any:
    """Run a tool by name with arguments from MiMo. Catches errors so a
    malformed call returns a string instead of crashing the loop."""
    try:
        if name == "list_files":
            return tools.list_files(root, args.get("rel_path", "."))
        if name == "find_files":
            return tools.find_files(root, args["glob_pattern"])
        if name == "search_code":
            return tools.search_code(
                root,
                args["pattern"],
                args.get("file_glob", "**/*"),
            )
        if name == "read_file":
            return tools.read_file(
                root,
                args["rel_path"],
                int(args.get("start_line", 1)),
                int(args["end_line"]) if args.get("end_line") is not None else None,
            )
        return f"Unknown tool: {name}"
    except Exception as e:
        return f"ERROR running {name}: {type(e).__name__}: {e}"


def _make_client() -> tuple[OpenAI, str]:
    api_key = os.environ["MIMO_API_KEY"]
    base_url = os.environ["MIMO_BASE_URL"]
    model = os.environ["MIMO_MODEL"]
    return OpenAI(api_key=api_key, base_url=base_url), model


def run_agent(
    question: str,
    codebase_root: Path,
    max_turns: int = MAX_TURNS,
) -> dict[str, Any]:
    """Run the agent loop. Returns {answer, trace, turns, usage}."""
    client, model = _make_client()
    root = codebase_root.resolve()

    system_prompt = SYSTEM_PROMPT_TEMPLATE.format(
        root=str(root),
        date=datetime.now(timezone.utc).strftime("%A, %B %d, %Y"),
    )

    messages: list[dict[str, Any]] = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": question},
    ]

    trace: list[dict[str, Any]] = []
    total_input = 0
    total_output = 0

    for turn in range(max_turns):
        resp = client.chat.completions.create(
            model=model,
            messages=messages,
            tools=TOOLS_SCHEMA,
            tool_choice="auto",
        )

        if resp.usage:
            total_input += resp.usage.prompt_tokens or 0
            total_output += resp.usage.completion_tokens or 0

        msg = resp.choices[0].message
        # Append the assistant's message verbatim so tool_calls stay linked.
        messages.append(msg.model_dump(exclude_none=True))

        if not msg.tool_calls:
            return {
                "answer": msg.content or "(no answer)",
                "trace": trace,
                "turns": turn + 1,
                "usage": {"input_tokens": total_input, "output_tokens": total_output},
            }

        for call in msg.tool_calls:
            name = call.function.name
            try:
                args = json.loads(call.function.arguments or "{}")
            except json.JSONDecodeError as e:
                args = {}
                result: Any = f"ERROR parsing arguments: {e}"
            else:
                result = _dispatch_tool(name, args, root)

            trace.append({"tool": name, "args": args, "turn": turn + 1})

            content = json.dumps(result, default=str)
            if len(content) > MAX_TOOL_RESULT_CHARS:
                content = content[:MAX_TOOL_RESULT_CHARS] + '..."[truncated]"'

            messages.append({
                "role": "tool",
                "tool_call_id": call.id,
                "content": content,
            })

    return {
        "answer": f"(Reached MAX_TURNS={max_turns} without a final answer. "
                  f"Try a more focused question or raise the limit.)",
        "trace": trace,
        "turns": max_turns,
        "usage": {"input_tokens": total_input, "output_tokens": total_output},
    }
